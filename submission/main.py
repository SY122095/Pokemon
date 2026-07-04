"""提出用エントリポイント(仕様書3.1節)。

tar.gz直下に配置される(サブフォルダ不可)。同じ階層に `cg/`(SDK)と
`ptcg_agent/`(自作パッケージ)がサブフォルダとして同梱される
(仕様書2.1節のDecision Gate: サンプル提出物自体が `cg/` を含む複数ファイル
構成であるため、これに倣う。実際にKaggle環境で通るかはWeek1の提出で確認する)。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cg.api import Observation, to_observation_class  # noqa: E402

from ptcg_agent import env_probe, heuristic  # noqa: E402
from ptcg_agent.belief import BeliefState  # noqa: E402
from ptcg_agent.evaluate import HeuristicEvaluator  # noqa: E402
from ptcg_agent.policy import Policy  # noqa: E402
from ptcg_agent.search import SearchEngine, TimeBudget  # noqa: E402
from ptcg_agent.sdk_data import load_attack_db  # noqa: E402

# Week1計測完了後(要件書FR-14解消後)はFalseにする。
env_probe.ENABLED = True


def read_deck_csv() -> list[int]:
    """deck.csvを読み込む。60枚のCard IDリストを返す(サンプルmain.py踏襲)。"""
    file_path = "deck.csv"
    if not os.path.exists(file_path):
        file_path = "/kaggle_simulations/agent/" + file_path
    with open(file_path, "r") as f:
        lines = f.read().split("\n")
    return [int(x) for x in lines if x.strip() != ""][:60]


_deck = read_deck_csv()
_policy: Policy | None = None


def _lazy_init() -> Policy:
    global _policy
    if _policy is not None:
        return _policy
    attack_db = load_attack_db()
    belief = BeliefState(own_deck=_deck)
    evaluator = HeuristicEvaluator()
    search_engine = SearchEngine(evaluator=evaluator, attack_db=attack_db)
    _policy = Policy(
        deck=_deck,
        belief=belief,
        search_engine=search_engine,
        time_budget=TimeBudget(seconds=1.5),
        attack_db=attack_db,
        evaluator=evaluator,
    )
    return _policy


def _safe_fallback(obs_dict: dict) -> list[int]:
    """最終防衛ライン(NFR-01)。いかなる例外もここで吸収し、必ず合法な手を返す。"""
    try:
        obs: Observation = to_observation_class(obs_dict)
        if obs.select is None:
            return list(_deck)
        return heuristic.safe_fallback(obs)
    except Exception:
        sel = (obs_dict or {}).get("select")
        if not sel:
            return list(_deck)
        n = max(sel.get("minCount", 0), 0)
        return list(range(min(n, len(sel.get("option", [])))))


def _sanitize(obs_dict: dict, result) -> list[int]:
    """返却直前の最終バリデーション(仕様書5章)。min/maxCount・範囲・重複を
    満たさない場合は安全な既定選択に差し替える。"""
    sel = (obs_dict or {}).get("select")
    if sel is None:
        if isinstance(result, list) and len(result) == 60 and all(isinstance(x, int) for x in result):
            return result
        return list(_deck)

    n_options = len(sel.get("option", []))
    min_count = sel.get("minCount", 0)
    max_count = sel.get("maxCount", n_options)

    ok = (
        isinstance(result, list)
        and min_count <= len(result) <= max_count
        and len(set(result)) == len(result)
        and all(isinstance(x, int) and 0 <= x < n_options for x in result)
    )
    return result if ok else _safe_fallback(obs_dict)


def agent(obs_dict: dict) -> list[int]:
    env_probe.log_static_env_once()
    env_probe.on_turn_start()
    try:
        policy = _lazy_init()
        result = policy.decide(obs_dict)
        result = _sanitize(obs_dict, result)
    except Exception:
        result = _safe_fallback(obs_dict)
    env_probe.on_turn_end(obs_dict)
    return result
