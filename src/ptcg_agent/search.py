"""PIMC(Perfect Information Monte Carlo)ベースの先読み探索エンジン(仕様書3.6節)。

v0実装のスコープ(Week2-3時点の初期実装であることを明示):
  - 単一選択(minCount<=1<=maxCount かつ選択肢が2つ以上)の局面のみ探索対象とする。
    複数選択(エネルギー複数選択等)は heuristic へ委譲する(将来拡張課題)。
  - 各決定化(Determinization)についてルートの各選択肢を1手適用し、
    heuristicによる浅いロールアウトを行った上で evaluate.win_probability
    により最終局面を評価する。
  - ルート行動の集約方式は2種類から選べる(いずれも単純平均は採用しない。
    単純平均はPIMCのstrategy fusion(決定化ごとに違う手を打てる前提の
    楽観バイアス)を助長するため)。
      - "majority_vote": 各決定化での最善行動の多数決。タイのみ平均価値で解決。
      - "lower_quantile"(既定): 各行動の価値分布の下位分位点(既定25%点)が
        最大の行動を選ぶ。ある行動が一部の決定化では高評価でも別の決定化では
        大きく裏目に出る(=下振れが大きい)場合にそれを避ける、より保守的な集約。
    自己対戦(サンプルデッキのミラー戦、先手/後手を入れ替えて合計120試合、
    SPRT judgement p0=0.5/p1=0.6)で比較した結果、lower_quantileが
    majority_voteに対して84勝36敗(llr=-12.18、REJECT=majority_vote側の
    優位仮説を明確に棄却)と有意に上回ったため、既定をlower_quantileへ変更した。
    詳細は `tests/test_search.py` の集約ロジック単体テストを参照。
  - 資源管理: 決定化ごとに search_begin -> 各分岐の探索 -> search_release
    -> search_end という単位で完結させ、リークを防ぐ(NFR-06)。
"""
from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass

from cg.api import Observation, search_begin, search_end, search_release, search_step

from ptcg_agent import heuristic
from ptcg_agent.belief import BeliefState, Determinization
from ptcg_agent.evaluate import Evaluator
from ptcg_agent.obs_utils import result_to_outcome


@dataclass
class TimeBudget:
    """FR-06/FR-14対応。実行環境の時間制限の形態(1手固定 or 時間バンク)が
    Week1の計測で判明するまでは、単純な壁時計デッドラインとして運用する。"""

    seconds: float = 1.5

    def deadline(self) -> float:
        return time.monotonic() + self.seconds


def _release_safe(search_id: int) -> None:
    try:
        search_release(search_id)
    except Exception:
        pass


def _end_safe() -> None:
    try:
        search_end()
    except Exception:
        pass


def _quantile(sorted_values: list[float], q: float) -> float:
    """線形補間による分位点(numpy非依存)。sorted_valuesは昇順ソート済みであること。"""
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    pos = q * (n - 1)
    lower = int(pos)
    upper = min(lower + 1, n - 1)
    frac = pos - lower
    return sorted_values[lower] * (1 - frac) + sorted_values[upper] * frac


class SearchEngine:
    def __init__(
        self,
        evaluator: Evaluator,
        n_determinizations: int = 6,
        rollout_depth: int = 6,
        attack_db=None,
        aggregation: str = "lower_quantile",
        quantile: float = 0.25,
    ):
        """
        Args:
            aggregation: ルート行動の集約方式。"lower_quantile"(既定)または
                "majority_vote"。自己対戦比較の結果はモジュールdocstring参照。
            quantile: aggregation="lower_quantile"時に使う分位点(0-1)。
        """
        self.evaluator = evaluator
        self.n_determinizations = n_determinizations
        self.rollout_depth = rollout_depth
        self.attack_db = attack_db
        self.aggregation = aggregation
        self.quantile = quantile

    def decide(self, obs: Observation, belief: BeliefState, time_budget: TimeBudget) -> list[int]:
        sel = obs.select
        if sel is None:
            return []
        n_options = len(sel.option)
        if not (sel.minCount <= 1 <= sel.maxCount) or n_options <= 1:
            return heuristic.decide(obs, self.attack_db)

        deadline = time_budget.deadline()
        determinizations = belief.sample(obs.current, self.n_determinizations)
        if not determinizations:
            return heuristic.decide(obs, self.attack_db)

        vote_counter: Counter[int] = Counter()
        value_lists: list[list[float]] = [[] for _ in range(n_options)]

        for det in determinizations:
            if time.monotonic() >= deadline:
                break
            best_action, action_values = self._search_one_determinization(obs, det, n_options, deadline)
            if best_action is not None:
                vote_counter[best_action] += 1
            for i, v in enumerate(action_values):
                if v is not None:
                    value_lists[i].append(v)

        if not vote_counter:
            return heuristic.decide(obs, self.attack_db)

        chosen = None
        if self.aggregation == "lower_quantile":
            chosen = self._choose_by_lower_quantile(value_lists)
        if chosen is None:
            chosen = self._choose_by_majority_vote(vote_counter, value_lists)
        return [chosen]

    def _choose_by_majority_vote(self, vote_counter: Counter[int], value_lists: list[list[float]]) -> int:
        max_votes = max(vote_counter.values())
        tied = [i for i, v in vote_counter.items() if v == max_votes]
        if len(tied) == 1:
            return tied[0]

        def avg(i: int) -> float:
            vals = value_lists[i]
            return sum(vals) / len(vals) if vals else -1.0

        return max(tied, key=avg)

    def _choose_by_lower_quantile(self, value_lists: list[list[float]]) -> int | None:
        scored = [
            (i, _quantile(sorted(vals), self.quantile)) for i, vals in enumerate(value_lists) if vals
        ]
        if not scored:
            return None
        return max(scored, key=lambda iv: iv[1])[0]

    def _search_one_determinization(self, obs: Observation, det: Determinization, n_options: int, deadline: float):
        action_values: list[float | None] = [None] * n_options
        try:
            root = search_begin(
                obs,
                det.your_deck,
                det.your_prize,
                det.opponent_deck,
                det.opponent_prize,
                det.opponent_hand,
                det.opponent_active,
            )
        except Exception:
            return None, action_values

        root_search_id = root.searchId
        try:
            for action_idx in range(n_options):
                if time.monotonic() >= deadline:
                    break
                action_values[action_idx] = self._evaluate_branch(
                    root_search_id, action_idx, obs.current.yourIndex, deadline
                )
        finally:
            _release_safe(root_search_id)
            _end_safe()

        valid = [(i, v) for i, v in enumerate(action_values) if v is not None]
        if not valid:
            return None, action_values
        best_action = max(valid, key=lambda iv: iv[1])[0]
        return best_action, action_values

    def _evaluate_branch(self, root_search_id: int, action_idx: int, your_index: int, deadline: float):
        try:
            state = search_step(root_search_id, [action_idx])
        except Exception:
            return None

        current_id = state.searchId
        depth = 0
        try:
            while depth < self.rollout_depth and time.monotonic() < deadline:
                branch_obs = state.observation
                current = branch_obs.current
                if current is not None and current.result is not None and current.result != -1:
                    return result_to_outcome(current.result, your_index)
                if branch_obs.select is None:
                    break
                choice = heuristic.decide(branch_obs, self.attack_db)
                if not choice:
                    break
                try:
                    state = search_step(current_id, choice)
                except Exception:
                    break
                current_id = state.searchId
                depth += 1

            current = state.observation.current
            if current is None:
                return None
            if current.result is not None and current.result != -1:
                return result_to_outcome(current.result, your_index)
            return self.evaluator.win_probability(current, your_index)
        finally:
            _release_safe(current_id)
