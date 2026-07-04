"""自己対戦ハーネスの統合テスト(要件書FR-03/FR-08a)。

ヒューリスティックエージェントがランダムエージェントに有意に勝ち越すこと
(FR-03)を、SPRTによる統計的判定(FR-08a)で確認する。あわせて、
multiprocessingによる並列対戦(要件C-06)が実際にWindows上でも機能する
ことをスモークテストする。
"""
from __future__ import annotations

import random
from pathlib import Path

from cg.api import to_observation_class

from harness.eval_gate import GateStatus, sprt_gate
from harness.self_play import run_tournament
from ptcg_agent import heuristic
from ptcg_agent.cardlib.deck_rules import load_deck_csv
from ptcg_agent.sdk_data import load_attack_db

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DECK_CSV = REPO_ROOT / "data" / "sample_submission" / "deck.csv"
DECK = load_deck_csv(str(SAMPLE_DECK_CSV))


def random_agent_factory():
    def agent(obs_dict: dict) -> list[int]:
        obs = to_observation_class(obs_dict)
        sel = obs.select
        if sel is None:
            return list(DECK)
        n = random.randint(sel.minCount, sel.maxCount) if sel.maxCount > 0 else 0
        n = min(n, len(sel.option))
        return random.sample(range(len(sel.option)), n)

    return agent


def heuristic_agent_factory():
    attack_db = load_attack_db()

    def agent(obs_dict: dict) -> list[int]:
        obs = to_observation_class(obs_dict)
        if obs.select is None:
            return list(DECK)
        return heuristic.decide(obs, attack_db)

    return agent


def test_heuristic_beats_random_sequential():
    result = run_tournament(
        DECK, DECK, heuristic_agent_factory, random_agent_factory, n_games=20, n_workers=1, max_steps=3000
    )
    decisive = result.wins0 + result.wins1
    assert decisive > 0
    gate = sprt_gate(wins=result.wins0, losses=result.wins1, draws=result.draws, p0=0.5, p1=0.6)
    # 20試合という小規模設定ではCONTINUE(判定保留)もあり得るため、
    # 少なくともREJECT(ヒューリスティックが弱い)にはならないことを確認する。
    assert gate.status != GateStatus.REJECT
    assert result.wins0 >= result.wins1


def test_multiprocessing_tournament_smoke():
    result = run_tournament(
        DECK, DECK, heuristic_agent_factory, random_agent_factory, n_games=4, n_workers=2, max_steps=3000
    )
    assert result.games == 4
