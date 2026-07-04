from pathlib import Path

from cg.api import to_observation_class
from cg.game import battle_finish, battle_start

from ptcg_agent.cardlib.deck_rules import load_deck_csv
from ptcg_agent.evaluate import HeuristicEvaluator

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DECK_CSV = REPO_ROOT / "data" / "sample_submission" / "deck.csv"


def test_win_probability_in_unit_range():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        evaluator = HeuristicEvaluator()
        p = evaluator.win_probability(obs.current, obs.current.yourIndex)
        assert 0.0 <= p <= 1.0
    finally:
        battle_finish()


def test_symmetric_state_is_near_half():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        evaluator = HeuristicEvaluator()
        your_index = obs.current.yourIndex
        p_you = evaluator.win_probability(obs.current, your_index)
        p_opp = evaluator.win_probability(obs.current, 1 - your_index)
        # 対称な初期状態なので概ね足して1になるはず
        assert abs((p_you + p_opp) - 1.0) < 1e-6
    finally:
        battle_finish()


def test_finished_game_returns_exact_outcome():
    evaluator = HeuristicEvaluator()

    class FakeState:
        result = 0

    assert evaluator.win_probability(FakeState(), 0) == 1.0
    assert evaluator.win_probability(FakeState(), 1) == 0.0
