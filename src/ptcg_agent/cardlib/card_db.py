"""カードメタデータ(EN_Card_Data.csv)の読み込み・集約。

CSVは同一Card IDに対して複数ワザがある場合に複数行へ分かれているため、
Card ID単位に集約して1エントリのlist[AttackEntry]へまとめる。
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

NA = "n/a"


@dataclass
class AttackEntry:
    name: str
    cost: str
    damage: str
    effect: str


@dataclass
class CardEntry:
    card_id: int
    name: str
    expansion: str
    collection_no: str
    stage: str  # "Basic Pokémon" / "Item" / "Supporter" 等 (Stage (Pokémon)/Type (Energy and Trainer))
    rule: str  # "n/a" / "Pokémon ex" / "Mega Pokémon ex" / "ACE SPEC"
    category: str  # "n/a" / "Tera(...)" / "Ancient" / "Future" / "Trainer's Pokémon（...）"
    previous_stage: str | None
    hp: int | None
    type_: str | None
    weakness: str | None
    resistance: str | None
    retreat: int | None
    attacks: list[AttackEntry] = field(default_factory=list)

    @property
    def is_pokemon(self) -> bool:
        return self.stage.endswith("Pokémon") and self.stage != "n/a"

    @property
    def is_basic_pokemon(self) -> bool:
        return self.stage == "Basic Pokémon"

    @property
    def is_ace_spec(self) -> bool:
        return self.rule == "ACE SPEC"

    @property
    def is_basic_energy(self) -> bool:
        return self.stage == "Basic Energy"


def _to_int(value: str) -> int | None:
    value = (value or "").strip()
    if value in ("", NA):
        return None
    try:
        return int(value)
    except ValueError:
        return None


def _to_opt_str(value: str) -> str | None:
    value = (value or "").strip()
    if value in ("", NA):
        return None
    return value


def load_card_db(csv_path: str | Path) -> dict[int, CardEntry]:
    """EN_Card_Data.csv (または同スキーマのJP版) をCard ID単位に集約して読み込む。

    Returns:
        dict[int, CardEntry]: Card ID -> CardEntry
    """
    csv_path = Path(csv_path)
    db: dict[int, CardEntry] = {}

    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            card_id = int(row["Card ID"])
            attack = None
            move_name = _to_opt_str(row.get("Move Name", ""))
            if move_name is not None:
                attack = AttackEntry(
                    name=move_name,
                    cost=(row.get("Cost", "") or "").strip(),
                    damage=(row.get("Damage", "") or "").strip(),
                    effect=(row.get("Effect Explanation", "") or "").strip(),
                )

            if card_id in db:
                if attack is not None:
                    db[card_id].attacks.append(attack)
                continue

            entry = CardEntry(
                card_id=card_id,
                name=row["Card Name"],
                expansion=row.get("Expansion", ""),
                collection_no=row.get("Collection No.", ""),
                stage=row.get("Stage (Pokémon)/Type (Energy and Trainer)", ""),
                rule=row.get("Rule", NA),
                category=row.get("Category", NA),
                previous_stage=_to_opt_str(row.get("Previous stage", "")),
                hp=_to_int(row.get("HP", "")),
                type_=_to_opt_str(row.get("Type", "")),
                weakness=_to_opt_str(row.get("Weakness", "")),
                resistance=_to_opt_str(row.get("Resistance (Type)", "")),
                retreat=_to_int(row.get("Retreat", "")),
                attacks=[attack] if attack is not None else [],
            )
            db[card_id] = entry

    return db


def max_damage_attack(entry: CardEntry) -> AttackEntry | None:
    """雑な数値抽出でダメージ最大のワザを返す（"n/a"や"XX+"等の非数値表記は0扱い）。"""
    best = None
    best_dmg = -1
    for atk in entry.attacks:
        digits = "".join(ch for ch in atk.damage if ch.isdigit())
        dmg = int(digits) if digits else 0
        if dmg > best_dmg:
            best_dmg = dmg
            best = atk
    return best
