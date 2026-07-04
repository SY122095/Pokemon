from pathlib import Path

from cg.api import to_observation_class
from cg.game import battle_finish, battle_start

from ptcg_agent.belief import BeliefState
from ptcg_agent.cardlib.deck_rules import load_deck_csv
from ptcg_agent.evaluate import HeuristicEvaluator
from ptcg_agent.search import SearchEngine, TimeBudget
from ptcg_agent.sdk_data import load_attack_db

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DECK_CSV = REPO_ROOT / "data" / "sample_submission" / "deck.csv"


def test_search_engine_returns_valid_choice():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        belief = BeliefState(own_deck=deck)
        evaluator = HeuristicEvaluator()
        attack_db = load_attack_db()
        engine = SearchEngine(evaluator=evaluator, n_determinizations=2, rollout_depth=2, attack_db=attack_db)

        result = engine.decide(obs, belief, TimeBudget(seconds=2.0))

        sel = obs.select
        assert isinstance(result, list)
        assert sel.minCount <= len(result) <= sel.maxCount
        assert len(set(result)) == len(result)
        assert all(0 <= idx < len(sel.option) for idx in result)
    finally:
        battle_finish()


def test_search_engine_respects_time_budget():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        belief = BeliefState(own_deck=deck)
        evaluator = HeuristicEvaluator()
        engine = SearchEngine(evaluator=evaluator, n_determinizations=4, rollout_depth=10)

        import time

        start = time.monotonic()
        result = engine.decide(obs, belief, TimeBudget(seconds=0.3))
        elapsed = time.monotonic() - start

        assert isinstance(result, list)
        # 多少のオーバーヘッドは許容しつつ、時間予算を大幅に超えないこと
        assert elapsed < 5.0
    finally:
        battle_finish()
