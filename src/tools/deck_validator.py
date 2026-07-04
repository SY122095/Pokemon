"""提出前デッキ完全バリデーション(要件書FR-16、仕様書3.3節/3.14節)。"""
from __future__ import annotations

import sys

from ptcg_agent.cardlib.card_db import load_card_db
from ptcg_agent.cardlib.deck_rules import DeckValidationResult, load_deck_csv, validate_deck


def validate_deck_file(deck_csv_path: str, card_csv_path: str) -> DeckValidationResult:
    deck = load_deck_csv(deck_csv_path)
    card_db = load_card_db(card_csv_path)
    return validate_deck(deck, card_db)


def main() -> int:
    if len(sys.argv) < 3:
        print("usage: python -m tools.deck_validator <deck.csv> <EN_Card_Data.csv>", file=sys.stderr)
        return 2
    result = validate_deck_file(sys.argv[1], sys.argv[2])
    if result.ok:
        print("OK: デッキは公式ルールに準拠しています。")
        return 0
    print("NG: デッキ検証エラー:")
    for e in result.errors:
        print(f"  - {e}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
