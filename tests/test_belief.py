from pathlib import Path

from cg.api import to_observation_class
from cg.game import battle_finish, battle_start

from ptcg_agent.belief import BeliefState
from ptcg_agent.cardlib.deck_rules import load_deck_csv

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_DECK_CSV = REPO_ROOT / "data" / "sample_submission" / "deck.csv"


def test_belief_sample_matches_required_counts():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    assert obs_dict is not None
    try:
        obs = to_observation_class(obs_dict)
        belief = BeliefState(own_deck=deck)
        determinizations = belief.sample(obs.current, n=5)
        assert len(determinizations) >= 1

        your_index = obs.current.yourIndex
        opp_index = 1 - your_index
        you = obs.current.players[your_index]
        opp = obs.current.players[opp_index]

        for det in determinizations:
            assert len(det.your_deck) == you.deckCount
            assert len(det.your_prize) == sum(1 for c in you.prize if c is None)
            assert len(det.opponent_deck) == opp.deckCount
            assert len(det.opponent_hand) == opp.handCount
            assert len(det.opponent_prize) == sum(1 for c in opp.prize if c is None)
    finally:
        battle_finish()


def test_belief_update_does_not_raise():
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        belief = BeliefState(own_deck=deck)
        belief.update(obs.logs, obs.current)
    finally:
        battle_finish()
