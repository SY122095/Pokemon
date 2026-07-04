"""統合意思決定ロジック(仕様書3.8節)。

belief更新 -> (可能なら)探索 -> 失敗/未設定ならheuristicフォールバック、
という一連の流れを1つの窓口にまとめる。main.pyはこのPolicy.decide()を
try/exceptで包み、さらに最終防衛ラインとしてheuristic.safe_fallbackを持つ
(NFR-01: 例外を外部に伝播させない)。
"""
from __future__ import annotations

from cg.api import Observation, to_observation_class

from ptcg_agent import heuristic
from ptcg_agent.belief import BeliefState
from ptcg_agent.evaluate import Evaluator
from ptcg_agent.search import SearchEngine, TimeBudget

PREFER_VARIANCE_WIN_PROB_THRESHOLD = 0.4


class Policy:
    def __init__(
        self,
        deck: list[int],
        belief: BeliefState,
        search_engine: SearchEngine | None = None,
        time_budget: TimeBudget | None = None,
        attack_db=None,
        evaluator: Evaluator | None = None,
    ):
        self.deck = deck
        self.belief = belief
        self.search_engine = search_engine
        self.time_budget = time_budget or TimeBudget()
        self.attack_db = attack_db
        self.evaluator = evaluator

    def decide(self, obs_dict: dict) -> list[int]:
        obs: Observation = to_observation_class(obs_dict)

        if obs.select is None:
            return list(self.deck)

        try:
            self.belief.update(obs.logs, obs.current)
        except Exception:
            pass

        if self.search_engine is not None:
            try:
                return self.search_engine.decide(obs, self.belief, self.time_budget)
            except Exception:
                pass

        prefer_variance = self._prefer_variance(obs)
        return heuristic.decide(obs, self.attack_db, prefer_variance=prefer_variance)

    def _prefer_variance(self, obs: Observation) -> bool:
        if self.evaluator is None or obs.current is None:
            return False
        try:
            p = self.evaluator.win_probability(obs.current, obs.current.yourIndex)
            return p < PREFER_VARIANCE_WIN_PROB_THRESHOLD
        except Exception:
            return False
