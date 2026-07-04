"""統計的合否判定(SPRT)・多様なスパーリングプール(仕様書3.11節、要件FR-08a)。

「有意に勝ち越す」という定性的な受け入れ基準を、逐次確率比検定(SPRT)による
定量的な合否判定に置き換える。あわせて、自分の最新版同士だけの自己対戦
(環境過適応を検出できない)に依存しないよう、多様な対戦相手プールを用いて
評価することを required とする。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from harness.self_play import AgentFactory, run_tournament


class GateStatus(Enum):
    ACCEPT = "accept"  # H1(候補が有意に強い)を採用
    REJECT = "reject"  # H0(有意差なし)で候補を棄却
    CONTINUE = "continue"  # 判定保留、追加対戦が必要


@dataclass
class GateResult:
    status: GateStatus
    llr: float
    wins: int
    losses: int
    draws: int


def sprt_llr(wins: int, losses: int, p0: float, p1: float) -> float:
    if wins == 0 and losses == 0:
        return 0.0
    return wins * math.log(p1 / p0) + losses * math.log((1 - p1) / (1 - p0))


def sprt_bounds(alpha: float, beta: float) -> tuple[float, float]:
    lower = math.log(beta / (1 - alpha))
    upper = math.log((1 - beta) / alpha)
    return lower, upper


def sprt_gate(
    wins: int,
    losses: int,
    draws: int = 0,
    p0: float = 0.5,
    p1: float = 0.55,
    alpha: float = 0.05,
    beta: float = 0.05,
) -> GateResult:
    """逐次確率比検定(SPRT)。引き分けはp0/p1の推定対象から除外し参考値として保持する。

    Args:
        p0: 帰無仮説の勝率(通常0.5=基準と差がない)。
        p1: 対立仮説の勝率(候補が有意に強いとみなす勝率、例: 0.55)。
        alpha: 第一種の誤り率(H0が正しいのにH1を採用してしまう確率)。
        beta: 第二種の誤り率(H1が正しいのにH0を採用してしまう確率)。
    """
    llr = sprt_llr(wins, losses, p0, p1)
    lower, upper = sprt_bounds(alpha, beta)
    if llr >= upper:
        status = GateStatus.ACCEPT
    elif llr <= lower:
        status = GateStatus.REJECT
    else:
        status = GateStatus.CONTINUE
    return GateResult(status=status, llr=llr, wins=wins, losses=losses, draws=draws)


@dataclass
class SparringMember:
    name: str
    agent_factory: AgentFactory
    deck: list[int]


class SparringPool:
    """対戦相手プール。ランダム/ヒューリスティック/過去バージョンの自分/
    複数デッキアーキタイプで多様化する(要件FR-08a)。"""

    def __init__(self):
        self.members: list[SparringMember] = []

    def add(self, name: str, agent_factory: AgentFactory, deck: list[int]) -> None:
        self.members.append(SparringMember(name=name, agent_factory=agent_factory, deck=deck))

    def __iter__(self):
        return iter(self.members)

    def __len__(self) -> int:
        return len(self.members)


def evaluate_candidate_against_pool(
    candidate_deck: list[int],
    candidate_agent_factory: AgentFactory,
    pool: SparringPool,
    games_per_opponent: int = 30,
    n_workers: int = 1,
    max_steps: int = 4000,
    p0: float = 0.5,
    p1: float = 0.55,
    alpha: float = 0.05,
    beta: float = 0.05,
) -> GateResult:
    """候補エージェントをプール内の全相手と対戦させ、合算した勝敗でSPRT判定する。"""
    total_wins = 0
    total_losses = 0
    total_draws = 0
    for member in pool:
        result = run_tournament(
            candidate_deck,
            member.deck,
            candidate_agent_factory,
            member.agent_factory,
            n_games=games_per_opponent,
            n_workers=n_workers,
            max_steps=max_steps,
        )
        total_wins += result.wins0
        total_losses += result.wins1
        total_draws += result.draws
    return sprt_gate(total_wins, total_losses, total_draws, p0=p0, p1=p1, alpha=alpha, beta=beta)
