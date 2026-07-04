"""Observation網羅ログ出力(デバッグ用、仕様書3.16節)。

自己対戦を走らせながら、出現したSelectContext/OptionType/LogTypeの
組み合わせを収集し、探索・belief実装の土台にする。

注記: cg SDKの `to_dataclass()` は生JSONのint値をEnum型へ変換しない
(dataclassの型ヒントに関わらずそのままintを格納する)ため、
`obs.select.context` 等は実行時には素のintであることが多い。
IntEnumは素のintと比較・ハッシュ互換なので判定ロジック自体には影響しないが、
`.name` 属性は無いため、ここでは値からEnum名を逆引きして記録する。
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from cg.api import LogType, OptionType, SelectContext, to_observation_class


def _enum_name(enum_cls, value) -> str:
    try:
        return enum_cls(value).name
    except Exception:
        return str(value)


class ObsStats:
    def __init__(self):
        self.select_context_counter: Counter[str] = Counter()
        self.option_type_counter: Counter[str] = Counter()
        self.log_type_counter: Counter[str] = Counter()
        self.n_observations = 0

    def record(self, obs_dict: dict) -> None:
        self.n_observations += 1
        try:
            obs = to_observation_class(obs_dict)
        except Exception:
            return

        if obs.select is not None:
            self.select_context_counter[_enum_name(SelectContext, obs.select.context)] += 1
            for opt in obs.select.option:
                self.option_type_counter[_enum_name(OptionType, opt.type)] += 1

        for log in obs.logs:
            self.log_type_counter[_enum_name(LogType, log.type)] += 1

    def summary(self) -> dict:
        return {
            "n_observations": self.n_observations,
            "select_context": dict(self.select_context_counter),
            "option_type": dict(self.option_type_counter),
            "log_type": dict(self.log_type_counter),
        }

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.summary(), ensure_ascii=False, indent=2), encoding="utf-8")
