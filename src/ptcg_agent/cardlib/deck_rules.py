"""公式ポケモンカードゲームのデッキ構築ルールに準拠したデッキバリデータ。

要件書 FR-16 / 仕様書 3.3節対応。
チェック項目:
  1. 枚数がちょうど60枚であること。
  2. たねポケモン(Basic Pokémon)が最低1枚含まれること。
  3. 基本エネルギーを除き、同名カードが4枚を超えて含まれないこと。
  4. ACE SPEC該当カードが2枚以上含まれないこと（1枚制限）。
  5. すべてのCard IDがカードDBに存在すること。

注記: エンジン(cabt Engine)と公式ルールの相違点ドキュメントは要調査
(要件書 8章6項)。相違点が判明次第、本モジュールへ反映する。
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ptcg_agent.cardlib.card_db import CardEntry

DECK_SIZE = 60
MAX_COPIES_PER_NAME = 4
MAX_ACE_SPEC = 1


@dataclass
class DeckValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)


def validate_deck(deck: list[int], card_db: dict[int, CardEntry]) -> DeckValidationResult:
    errors: list[str] = []

    if len(deck) != DECK_SIZE:
        errors.append(f"デッキ枚数は{DECK_SIZE}枚である必要があります(現在{len(deck)}枚)。")

    unknown_ids = sorted({cid for cid in deck if cid not in card_db})
    if unknown_ids:
        errors.append(f"カードDBに存在しないCard IDが含まれています: {unknown_ids}")

    known_deck = [cid for cid in deck if cid in card_db]

    has_basic_pokemon = any(card_db[cid].is_basic_pokemon for cid in known_deck)
    if not has_basic_pokemon:
        errors.append("たねポケモン(Basic Pokémon)が最低1枚必要です。")

    name_counter: Counter[str] = Counter()
    for cid in known_deck:
        entry = card_db[cid]
        if entry.is_basic_energy:
            continue  # 基本エネルギーは枚数制限の対象外
        name_counter[entry.name] += 1
    over_limit = {name: n for name, n in name_counter.items() if n > MAX_COPIES_PER_NAME}
    if over_limit:
        errors.append(f"同名カードは{MAX_COPIES_PER_NAME}枚までです。違反: {over_limit}")

    ace_spec_ids = [cid for cid in known_deck if card_db[cid].is_ace_spec]
    if len(ace_spec_ids) > MAX_ACE_SPEC:
        names = [card_db[cid].name for cid in ace_spec_ids]
        errors.append(f"ACE SPECは{MAX_ACE_SPEC}枚までです。違反: {names}")

    return DeckValidationResult(ok=(len(errors) == 0), errors=errors)


def load_deck_csv(path: str) -> list[int]:
    with open(path, "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f.read().split("\n")]
    return [int(x) for x in lines if x != ""]
