"""盤面評価関数(仕様書3.7節)。

コンペのレーティングは勝敗のみで決まり点差は影響しない(C-10)ため、
評価値は単なるスコアではなく「自分が勝つ確率(win probability)」として
解釈できるようロジスティック変換でキャリブレーションする。

初期実装は線形結合の特徴量(プライズ差・HP差・ベンチ差・手札差・状態異常・
山札切れリスク)によるヒューリスティックで、重みは自己対戦の勝率を見ながら
チューニングする想定(NFR-09: 将来的にNN/GBDTへ差し替え可能なプロトコルに準拠)。
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from cg.api import PlayerState, State

from ptcg_agent.obs_utils import result_to_outcome

_CONDITION_PENALTY = {
    "poisoned": 0.5,
    "burned": 0.5,
    "asleep": 1.0,
    "paralyzed": 1.0,
    "confused": 0.5,
}


class Evaluator(Protocol):
    def win_probability(self, state: State, your_index: int) -> float:
        ...


def _hp_fraction_sum(player: PlayerState) -> float:
    total = 0.0
    pokemons = [p for p in player.active if p is not None] + list(player.bench)
    for p in pokemons:
        if not p.maxHp:
            continue
        total += p.hp / p.maxHp
    return total


def _condition_penalty(player: PlayerState) -> float:
    penalty = 0.0
    if player.poisoned:
        penalty += _CONDITION_PENALTY["poisoned"]
    if player.burned:
        penalty += _CONDITION_PENALTY["burned"]
    if player.asleep:
        penalty += _CONDITION_PENALTY["asleep"]
    if player.paralyzed:
        penalty += _CONDITION_PENALTY["paralyzed"]
    if player.confused:
        penalty += _CONDITION_PENALTY["confused"]
    return penalty


def _deckout_risk(player: PlayerState, threshold: int = 3) -> float:
    if player.deckCount <= threshold:
        return float(threshold + 1 - player.deckCount)
    return 0.0


@dataclass
class HeuristicEvaluator:
    weight_prize: float = 3.0
    weight_hp: float = 1.0
    weight_bench: float = 0.5
    weight_hand: float = 0.2
    weight_condition: float = 0.6
    weight_deckout_risk: float = 2.0
    logistic_k: float = 0.6

    def raw_score(self, state: State, your_index: int) -> float:
        opp_index = 1 - your_index
        you = state.players[your_index]
        opp = state.players[opp_index]

        prize_adv = len(opp.prize) - len(you.prize)
        hp_adv = _hp_fraction_sum(you) - _hp_fraction_sum(opp)
        bench_adv = len(you.bench) - len(opp.bench)
        hand_adv = you.handCount - opp.handCount
        condition_adv = _condition_penalty(opp) - _condition_penalty(you)
        deckout_adv = _deckout_risk(opp) - _deckout_risk(you)

        return (
            self.weight_prize * prize_adv
            + self.weight_hp * hp_adv
            + self.weight_bench * bench_adv
            + self.weight_hand * hand_adv
            + self.weight_condition * condition_adv
            + self.weight_deckout_risk * deckout_adv
        )

    def win_probability(self, state: State, your_index: int) -> float:
        if state.result is not None and state.result != -1:
            return result_to_outcome(state.result, your_index)
        score = self.raw_score(state, your_index)
        return 1.0 / (1.0 + math.exp(-self.logistic_k * score))
