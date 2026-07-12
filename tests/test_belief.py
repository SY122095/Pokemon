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


def test_sample_auto_switches_to_constrained_mode_under_high_rejection():
    """FR-05a: 素朴な棄却サンプリングの棄却率が高すぎる場合、確定情報を
    優先的に割り付けるconstrainedモードへ自動的に切り替わり、要求数nを
    満たす決定化を返せること。あえて60枚に満たない(=需要を満たせない)
    劣悪なarchetype_priorを与えて棄却が常態化する状況を作る。"""
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    obs_dict, _start_data = battle_start(deck, deck)
    try:
        obs = to_observation_class(obs_dict)
        hostile_prior = [[deck[0]] * 10]  # 60枚ぶんの需要を満たせない劣悪な候補
        belief = BeliefState(own_deck=deck, archetype_prior=hostile_prior)

        n = 5
        determinizations = belief.sample(obs.current, n=n, mode="rejection")

        # 素朴な棄却のみだと毎回失敗するはずだが、自動切替により要求数を満たす
        assert len(determinizations) == n
    finally:
        battle_finish()
