from pathlib import Path

from ptcg_agent.cardlib.card_db import load_card_db, max_damage_attack

REPO_ROOT = Path(__file__).resolve().parents[1]
CARD_CSV = REPO_ROOT / "data" / "EN_Card_Data.csv"


def test_load_card_db_known_counts():
    db = load_card_db(CARD_CSV)
    # 仕様書記載の実データ検証済み値(総行数2022、ユニークCard ID 1267)
    assert len(db) == 1267


def test_multi_attack_card_aggregated():
    db = load_card_db(CARD_CSV)
    scrafty = db[21]
    assert scrafty.name == "Scrafty"
    assert len(scrafty.attacks) == 2
    names = {a.name for a in scrafty.attacks}
    assert "High Jump Kick" in names


def test_basic_energy_flagged():
    db = load_card_db(CARD_CSV)
    entry = db[1]
    assert entry.is_basic_energy
    assert not entry.is_pokemon


def test_ace_spec_and_basic_pokemon_flags():
    db = load_card_db(CARD_CSV)
    ace_specs = [c for c in db.values() if c.is_ace_spec]
    basics = [c for c in db.values() if c.is_basic_pokemon]
    assert len(ace_specs) == 29
    # 958はCSVの行数ベース(複数ワザ持ちで重複)の数。card_db.pyはCard ID単位に
    # 集約するため、ユニークなたねポケモン数はそれより少なくなる。
    assert len(basics) == 595


def test_max_damage_attack():
    db = load_card_db(CARD_CSV)
    scrafty = db[21]
    best = max_damage_attack(scrafty)
    assert best is not None
    assert best.name == "High Jump Kick"
