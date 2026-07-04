"""デッキ最適化ツール(要件書FR-09、仕様書3.15節)。

候補デッキ群を自己対戦で比較するだけでなく、`metagame.archetype_db` の
`expected_winrate_source()` を用いて実際のメタ分布に対する期待勝率で
採用デッキを評価する(自己対戦プール内勝率だけに頼らない、メタゲームとしての
デッキ選択)。archetype_dbが未収集(空)の場合はプール内勝率のみで順位付けする。
"""
from __future__ import annotations

from dataclasses import dataclass

from harness.self_play import AgentFactory, run_tournament
from metagame.archetype_db import ArchetypeDB


@dataclass
class DeckScore:
    deck_name: str
    winrate_vs_pool: float
    winrate_vs_meta: float | None
    games_played: int


def evaluate_against_self_play_pool(
    candidate_deck: list[int],
    candidate_agent_factory: AgentFactory,
    opponent_decks: dict[str, list[int]],
    opponent_agent_factory: AgentFactory,
    games_per_opponent: int = 20,
    n_workers: int = 1,
) -> float:
    wins = 0
    total = 0
    for _name, opp_deck in opponent_decks.items():
        result = run_tournament(
            candidate_deck,
            opp_deck,
            candidate_agent_factory,
            opponent_agent_factory,
            n_games=games_per_opponent,
            n_workers=n_workers,
        )
        wins += result.wins0
        total += result.games - result.incomplete
    return wins / total if total else 0.0


def evaluate_against_meta(
    candidate_deck: list[int],
    candidate_agent_factory: AgentFactory,
    archetype_db: ArchetypeDB,
    opponent_agent_factory: AgentFactory,
    games_per_archetype: int = 20,
    n_workers: int = 1,
) -> float | None:
    freqs = archetype_db.expected_winrate_source()
    if not freqs:
        return None
    weighted_sum = 0.0
    weight_total = 0.0
    for archetype, freq in freqs:
        opp_deck = archetype_db.to_candidate_deck(archetype)
        if not opp_deck:
            continue
        result = run_tournament(
            candidate_deck,
            opp_deck,
            candidate_agent_factory,
            opponent_agent_factory,
            n_games=games_per_archetype,
            n_workers=n_workers,
        )
        decisive = result.games - result.incomplete
        if decisive == 0:
            continue
        winrate = result.wins0 / decisive
        weighted_sum += winrate * freq
        weight_total += freq
    return weighted_sum / weight_total if weight_total else None


def rank_candidates(
    candidates: dict[str, list[int]],
    agent_factory: AgentFactory,
    opponent_decks: dict[str, list[int]],
    opponent_agent_factory: AgentFactory,
    archetype_db: ArchetypeDB | None = None,
    games_per_opponent: int = 20,
    n_workers: int = 1,
) -> list[DeckScore]:
    scores = []
    for name, deck in candidates.items():
        winrate_pool = evaluate_against_self_play_pool(
            deck,
            agent_factory,
            opponent_decks,
            opponent_agent_factory,
            games_per_opponent=games_per_opponent,
            n_workers=n_workers,
        )
        winrate_meta = None
        if archetype_db is not None:
            winrate_meta = evaluate_against_meta(
                deck,
                agent_factory,
                archetype_db,
                opponent_agent_factory,
                games_per_archetype=games_per_opponent,
                n_workers=n_workers,
            )
        scores.append(
            DeckScore(
                deck_name=name,
                winrate_vs_pool=winrate_pool,
                winrate_vs_meta=winrate_meta,
                games_played=games_per_opponent * len(opponent_decks),
            )
        )

    scores.sort(
        key=lambda s: (s.winrate_vs_meta if s.winrate_vs_meta is not None else s.winrate_vs_pool),
        reverse=True,
    )
    return scores
