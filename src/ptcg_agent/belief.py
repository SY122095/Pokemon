"""隠れ情報推定(仕様書3.5節)。

自分のデッキ構成はdeck.csvから既知であるため、自分側は「不可視カードプール
(残りデッキ+未確認プライズ)」を厳密に算出し、デッキ枚数・プライズ枚数に
合わせてランダムに割り付ける(構成が既知の下での割当なので不確実性は小さい)。

相手側は、metagame.archetype_db から得られるアーキタイプの事前分布
(未接続の間は archetype_prior 引数で候補デッキのリストを直接渡せる)から
候補デッキをサンプリングし、既知の可視カードを差し引いた不可視プールから
hand/deck/prize/(必要ならactive)を割り付ける。

v0の簡略化: `update()`はログ中に登場した相手のCard ID(一度でも見えたカード)を
記録し、盤面から再構築した可視カード集合とマージすることで、「一度見えた後に
再び伏せられた(サーチ効果で確認後シャッフル等)」カードの取りこぼしを軽減する。
過去ログの完全な逐次追跡(ドロー枚数の厳密な帳尻合わせ等)は将来の拡張課題とする。
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, field

from cg.api import Log, State

from ptcg_agent.cardlib.card_db import CardEntry


@dataclass
class Determinization:
    your_deck: list[int]
    your_prize: list[int]
    opponent_deck: list[int]
    opponent_prize: list[int]
    opponent_hand: list[int]
    opponent_active: list[int]


def _pokemon_ids_in(card_db: dict[int, CardEntry] | None, ids: list[int]) -> list[int]:
    if card_db is None:
        return list(ids)
    result = [cid for cid in ids if card_db.get(cid) is not None and card_db[cid].is_pokemon]
    return result or list(ids)


class BeliefState:
    def __init__(
        self,
        own_deck: list[int],
        archetype_prior: list[list[int]] | None = None,
        card_db: dict[int, CardEntry] | None = None,
    ):
        self.own_deck = list(own_deck)
        self.archetype_prior = archetype_prior or [list(own_deck)]
        self.card_db = card_db
        self._ever_seen_opponent: Counter[int] = Counter()

    def update(self, logs: list[Log], current: State) -> None:
        your_index = current.yourIndex
        opp_index = 1 - your_index
        for log in logs:
            if log.playerIndex == opp_index and log.cardId is not None:
                self._ever_seen_opponent[log.cardId] += 1
            # 2枚関係のログ(EVOLVE/SWITCH等)にも対象側のcardIdが載ることがある
            for attr in ("cardIdTarget", "cardIdActive", "cardIdBench", "cardIdBefore", "cardIdAfter"):
                val = getattr(log, attr, None)
                if log.playerIndex == opp_index and val is not None:
                    self._ever_seen_opponent[val] += 1

    def sample(self, current: State, n: int, mode: str = "rejection") -> list[Determinization]:
        best_effort = mode == "constrained"
        auto_switch_checked = best_effort  # constrained指定なら最初から切替済み扱い
        results: list[Determinization] = []
        attempts = 0
        max_attempts = n * 5 + 10
        min_attempts_before_check = max(n, 5)
        while len(results) < n and attempts < max_attempts:
            attempts += 1
            det = self._sample_one(current, best_effort=best_effort)
            if det is not None:
                results.append(det)

            # FR-05a対応: 終盤で観測制約が増えると素朴な棄却サンプリングの
            # 棄却率が跳ね上がり実用時間で回らなくなる典型パターンがあるため、
            # 棄却率が高すぎる場合は確定情報を優先的に割り付ける
            # constrainedモード(best_effort=True)へ自動的に切り替える。
            if (
                not auto_switch_checked
                and not best_effort
                and attempts >= min_attempts_before_check
                and (len(results) / attempts) < 0.3
            ):
                best_effort = True
                auto_switch_checked = True

        if not results:
            det = self._sample_one(current, best_effort=True)
            if det is not None:
                results.append(det)
        return results

    def _sample_one(self, state: State, best_effort: bool) -> Determinization | None:
        your_index = state.yourIndex
        opp_index = 1 - your_index
        you = state.players[your_index]
        opp = state.players[opp_index]

        visible_own = _visible_cards(you)
        own_pool = Counter(self.own_deck)
        own_pool.subtract(visible_own)
        invisible_own = _counter_to_list(own_pool)

        need_deck = you.deckCount
        need_prize_unknown = sum(1 for c in you.prize if c is None)

        if len(invisible_own) < need_deck + need_prize_unknown:
            if not best_effort:
                return None
            while len(invisible_own) < need_deck + need_prize_unknown:
                invisible_own.append(random.choice(self.own_deck))

        random.shuffle(invisible_own)
        your_deck = invisible_own[:need_deck]
        your_prize = invisible_own[need_deck : need_deck + need_prize_unknown]

        candidate = list(random.choice(self.archetype_prior))
        visible_opp = _visible_cards(opp)
        for cid, cnt in self._ever_seen_opponent.items():
            visible_opp[cid] = max(visible_opp[cid], cnt)

        candidate_pool = Counter(candidate)
        candidate_pool.subtract(visible_opp)
        invisible_opp = _counter_to_list(candidate_pool)

        # ever_seenだが候補プールに含まれていなかったカードは強制的に組み込む
        # (アーキタイプ推定ミスの補正、best_effort/rejection共通)
        deficit = Counter(visible_opp)
        deficit.subtract(Counter(candidate))
        for cid, cnt in deficit.items():
            if cnt > 0:
                invisible_opp.extend([cid] * cnt)

        need_opp_deck = opp.deckCount
        need_opp_hand = opp.handCount
        need_opp_prize_unknown = sum(1 for c in opp.prize if c is None)
        need_total = need_opp_deck + need_opp_hand + need_opp_prize_unknown

        if len(invisible_opp) < need_total:
            if not best_effort:
                return None
            pool_source = candidate if candidate else self.own_deck
            while len(invisible_opp) < need_total:
                invisible_opp.append(random.choice(pool_source))

        random.shuffle(invisible_opp)
        opponent_deck = invisible_opp[:need_opp_deck]
        opponent_hand = invisible_opp[need_opp_deck : need_opp_deck + need_opp_hand]
        opponent_prize = invisible_opp[
            need_opp_deck + need_opp_hand : need_opp_deck + need_opp_hand + need_opp_prize_unknown
        ]

        opponent_active: list[int] = []
        if len(opp.active) > 0 and opp.active[0] is None:
            pokemon_candidates = _pokemon_ids_in(self.card_db, candidate or self.own_deck)
            opponent_active = [random.choice(pokemon_candidates)]

        return Determinization(
            your_deck=your_deck,
            your_prize=your_prize,
            opponent_deck=opponent_deck,
            opponent_prize=opponent_prize,
            opponent_hand=opponent_hand,
            opponent_active=opponent_active,
        )


def _visible_cards(player) -> Counter:
    visible: Counter = Counter()
    for c in player.hand or []:
        visible[c.id] += 1
    for c in player.discard:
        visible[c.id] += 1
    pokemons = [p for p in player.active if p is not None] + list(player.bench)
    for p in pokemons:
        visible[p.id] += 1
        for e in p.energyCards:
            visible[e.id] += 1
        for t in p.tools:
            visible[t.id] += 1
        for pe in p.preEvolution:
            visible[pe.id] += 1
    for c in player.prize:
        if c is not None:
            visible[c.id] += 1
    return visible


def _counter_to_list(counter: Counter) -> list[int]:
    result: list[int] = []
    for cid, cnt in counter.items():
        if cnt > 0:
            result.extend([cid] * cnt)
    return result
