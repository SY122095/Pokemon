from pathlib import Path

from ptcg_agent.cardlib.card_db import load_card_db
from ptcg_agent.cardlib.deck_rules import load_deck_csv, validate_deck

REPO_ROOT = Path(__file__).resolve().parents[1]
CARD_CSV = REPO_ROOT / "data" / "EN_Card_Data.csv"
SAMPLE_DECK_CSV = REPO_ROOT / "data" / "sample_submission" / "deck.csv"


def _db():
    return load_card_db(CARD_CSV)


def test_deck_size_must_be_60():
    db = _db()
    basic_id = next(cid for cid, e in db.items() if e.is_basic_pokemon)
    result = validate_deck([basic_id] * 59, db)
    assert not result.ok
    assert any("60枚" in e for e in result.errors)


def test_requires_basic_pokemon():
    db = _db()
    energy_id = next(cid for cid, e in db.items() if e.is_basic_energy)
    result = validate_deck([energy_id] * 60, db)
    assert not result.ok
    assert any("たねポケモン" in e for e in result.errors)


def test_same_name_limit_of_4():
    db = _db()
    basic_id = next(cid for cid, e in db.items() if e.is_basic_pokemon)
    result = validate_deck([basic_id] * 60, db)
    assert not result.ok
    assert any("同名カード" in e for e in result.errors)


def test_basic_energy_exempt_from_name_limit():
    db = _db()
    basic_id = next(cid for cid, e in db.items() if e.is_basic_pokemon)
    energy_id = next(cid for cid, e in db.items() if e.is_basic_energy)
    deck = [basic_id] * 4 + [energy_id] * 56
    result = validate_deck(deck, db)
    # 同名枚数制限には引っかからないはず(基本エネルギーは対象外)
    assert not any("同名カード" in e for e in result.errors)


def test_ace_spec_limit_of_1():
    db = _db()
    ace_ids = [cid for cid, e in db.items() if e.is_ace_spec]
    assert len(ace_ids) >= 2
    basic_id = next(cid for cid, e in db.items() if e.is_basic_pokemon)
    deck = [ace_ids[0], ace_ids[1]] + [basic_id] * 58
    result = validate_deck(deck, db)
    assert not result.ok
    assert any("ACE SPEC" in e for e in result.errors)


def test_sample_deck_loads_and_validates_without_crash():
    db = _db()
    deck = load_deck_csv(str(SAMPLE_DECK_CSV))
    assert len(deck) == 60
    result = validate_deck(deck, db)
    # サンプルデッキがルールに適合するかは問わないが、判定自体は例外なく完了すること
    assert isinstance(result.ok, bool)
