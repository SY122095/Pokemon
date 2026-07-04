"""ローカルレーティング計算(仕様書3.12節)。簡易Eloで候補エージェント・
候補デッキの相対的な強さを継続的に比較する。"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EloTracker:
    k: float = 32.0
    ratings: dict[str, float] = field(default_factory=dict)

    def get(self, name: str, default: float = 1000.0) -> float:
        return self.ratings.setdefault(name, default)

    def expected(self, ra: float, rb: float) -> float:
        return 1.0 / (1.0 + 10 ** ((rb - ra) / 400.0))

    def update(self, name_a: str, name_b: str, score_a: float) -> tuple[float, float]:
        """score_a: 1.0=Aの勝ち, 0.0=Aの負け, 0.5=引き分け"""
        ra = self.get(name_a)
        rb = self.get(name_b)
        ea = self.expected(ra, rb)
        eb = 1.0 - ea
        new_ra = ra + self.k * (score_a - ea)
        new_rb = rb + self.k * ((1.0 - score_a) - eb)
        self.ratings[name_a] = new_ra
        self.ratings[name_b] = new_rb
        return new_ra, new_rb

    def apply_match_result(self, name_a: str, name_b: str, result: int) -> None:
        """result: 0=Aの勝ち(player0視点), 1=Bの勝ち, 2=引き分け"""
        if result == 0:
            self.update(name_a, name_b, 1.0)
        elif result == 1:
            self.update(name_a, name_b, 0.0)
        elif result == 2:
            self.update(name_a, name_b, 0.5)
