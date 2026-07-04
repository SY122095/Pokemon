"""ローカル自己対戦ハーネス(仕様書3.10節)。

`cg.game`(battle_start/battle_select/battle_finish)を用いて1対戦を実行する。

**重要な制約(要件C-06)**: `cg.game.Battle` は `battle_ptr` をクラス変数
(プロセス内グローバル)として保持するシングルトンであり、1プロセスで同時に
扱える対戦は1つのみ。並列対戦は必ず `multiprocessing` でプロセスを分離する
こと(スレッドプールは対戦状態を破壊するため使用禁止)。
"""
from __future__ import annotations

import multiprocessing
from dataclasses import dataclass
from typing import Callable

from cg.game import battle_finish, battle_select, battle_start

AgentFn = Callable[[dict], list[int]]
AgentFactory = Callable[[], AgentFn]


@dataclass
class MatchResult:
    result: int  # 0=player0勝ち, 1=player1勝ち, 2=引き分け, -1=未決着(max_steps到達等)
    steps: int


def run_match(
    deck0: list[int],
    deck1: list[int],
    agent0: AgentFn,
    agent1: AgentFn,
    max_steps: int = 4000,
) -> MatchResult:
    obs_dict, start_data = battle_start(deck0, deck1)
    if obs_dict is None:
        return MatchResult(result=-1, steps=0)

    agents = [agent0, agent1]
    step = 0
    try:
        for step in range(max_steps):
            current = obs_dict.get("current")
            if current is not None and current.get("result", -1) not in (None, -1):
                return MatchResult(result=current["result"], steps=step)
            select = obs_dict.get("select")
            if select is None:
                break
            player_index = (current or {}).get("yourIndex", 0)
            choice = agents[player_index](obs_dict)
            obs_dict = battle_select(choice)
        else:
            return MatchResult(result=-1, steps=max_steps)
        return MatchResult(result=-1, steps=step)
    finally:
        battle_finish()


def _run_one(args):
    deck0, deck1, agent0_factory, agent1_factory, max_steps = args
    agent0 = agent0_factory()
    agent1 = agent1_factory()
    return run_match(deck0, deck1, agent0, agent1, max_steps=max_steps)


@dataclass
class TournamentResult:
    wins0: int = 0
    wins1: int = 0
    draws: int = 0
    incomplete: int = 0
    total_steps: int = 0

    @property
    def games(self) -> int:
        return self.wins0 + self.wins1 + self.draws + self.incomplete


def run_tournament(
    deck0: list[int],
    deck1: list[int],
    agent0_factory: AgentFactory,
    agent1_factory: AgentFactory,
    n_games: int,
    n_workers: int = 1,
    max_steps: int = 4000,
) -> TournamentResult:
    """multiprocessing.Pool で複数対戦を並列実行する(要件C-06対応)。

    agent0_factory/agent1_factory は「呼び出すとAgentFnを返す」0引数callable
    とし、モジュールレベル関数であること(Windowsのspawn方式multiprocessingで
    pickle化するため、ローカル関数・lambdaは不可)。
    """
    tasks = [(deck0, deck1, agent0_factory, agent1_factory, max_steps) for _ in range(n_games)]
    if n_workers <= 1:
        raw_results = [_run_one(t) for t in tasks]
    else:
        with multiprocessing.Pool(processes=n_workers) as pool:
            raw_results = pool.map(_run_one, tasks)

    tournament = TournamentResult()
    for r in raw_results:
        tournament.total_steps += r.steps
        if r.result == 0:
            tournament.wins0 += 1
        elif r.result == 1:
            tournament.wins1 += 1
        elif r.result == 2:
            tournament.draws += 1
        else:
            tournament.incomplete += 1
    return tournament
