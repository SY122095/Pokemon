"""アーキタイプ推定・クラスタリング・頻度分布DB(仕様書3.4.3節)。

収集したリプレイの「revealされたカード集合」からJaccard類似度ベースの
簡易クラスタリングでアーキタイプを推定し、頻度分布として保持する。
belief.py / deck_builder.py はこのDBの出力(sample_prior / expected_winrate_source)
を消費する。

既知の限界(v0):
  - revealされたカード集合は対戦中に見えた「部分観測」でありデッキ全60枚では
    ない。`to_candidate_deck` はcore_cardsを重み順に反復してdeck_size枚まで
    埋める近似(パディング)であり、精緻な復元ではない。実データ収集量が
    増えた段階で改善する。
  - サンプル数が少ない収集初期は信頼性が低いため、belief.pyの事前分布は
    既知アーキタイプの手動リストとの併用を推奨する(ロードマップWeek2-3参照)。
"""
from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass, field
from pathlib import Path

from metagame.replay_parse import ParsedMatch

JACCARD_MERGE_THRESHOLD = 0.35


@dataclass
class Archetype:
    archetype_id: str
    core_cards: dict[int, int] = field(default_factory=dict)  # card_id -> 出現回数(重み)
    match_count: int = 0
    last_updated: float = field(default_factory=time.time)
    sample_match_ids: list[str] = field(default_factory=list)

    def card_id_set(self) -> set[int]:
        return set(self.core_cards.keys())


def _jaccard(a: set[int], b: set[int]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


class ArchetypeDB:
    def __init__(self):
        self.archetypes: dict[str, Archetype] = {}
        self.total_matches = 0
        self._next_id = 0

    def update(self, parsed_matches: list[ParsedMatch]) -> None:
        for match in parsed_matches:
            for _player_index, cards in match.player_revealed_cards.items():
                if not cards:
                    continue
                self._absorb(cards)
                self.total_matches += 1

    def _absorb(self, cards: set[int]) -> None:
        best_id = None
        best_sim = 0.0
        for aid, arche in self.archetypes.items():
            sim = _jaccard(cards, arche.card_id_set())
            if sim > best_sim:
                best_sim = sim
                best_id = aid

        if best_id is not None and best_sim >= JACCARD_MERGE_THRESHOLD:
            arche = self.archetypes[best_id]
            for cid in cards:
                arche.core_cards[cid] = arche.core_cards.get(cid, 0) + 1
            arche.match_count += 1
            arche.last_updated = time.time()
            return

        new_id = f"arch_{self._next_id}"
        self._next_id += 1
        self.archetypes[new_id] = Archetype(
            archetype_id=new_id,
            core_cards={cid: 1 for cid in cards},
            match_count=1,
        )

    def frequencies(self) -> list[tuple[Archetype, float]]:
        total = sum(a.match_count for a in self.archetypes.values()) or 1
        return [(a, a.match_count / total) for a in self.archetypes.values()]

    def expected_winrate_source(self) -> list[tuple[Archetype, float]]:
        """deck_builder.pyがメタ分布に対する期待勝率を計算する際の入力を提供する。"""
        return self.frequencies()

    def to_candidate_deck(self, archetype: Archetype, deck_size: int = 60) -> list[int]:
        if not archetype.core_cards:
            return []
        ordered = sorted(archetype.core_cards.items(), key=lambda kv: -kv[1])
        deck: list[int] = []
        i = 0
        while len(deck) < deck_size:
            cid, _ = ordered[i % len(ordered)]
            deck.append(cid)
            i += 1
        return deck[:deck_size]

    def sample_prior(self, n: int, deck_size: int = 60) -> list[list[int]]:
        freqs = self.frequencies()
        if not freqs:
            return []
        archetypes = [a for a, _ in freqs]
        weights = [w for _, w in freqs]
        chosen = random.choices(archetypes, weights=weights, k=n)
        return [self.to_candidate_deck(a, deck_size) for a in chosen]

    def save(self, path: Path) -> None:
        payload = {
            "total_matches": self.total_matches,
            "next_id": self._next_id,
            "archetypes": {
                aid: {
                    "archetype_id": a.archetype_id,
                    "core_cards": a.core_cards,
                    "match_count": a.match_count,
                    "last_updated": a.last_updated,
                    "sample_match_ids": a.sample_match_ids,
                }
                for aid, a in self.archetypes.items()
            },
        }
        Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "ArchetypeDB":
        db = cls()
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        db.total_matches = data.get("total_matches", 0)
        db._next_id = data.get("next_id", 0)
        for aid, raw in data.get("archetypes", {}).items():
            db.archetypes[aid] = Archetype(
                archetype_id=raw["archetype_id"],
                core_cards={int(k): v for k, v in raw["core_cards"].items()},
                match_count=raw["match_count"],
                last_updated=raw.get("last_updated", time.time()),
                sample_match_ids=raw.get("sample_match_ids", []),
            )
        return db
