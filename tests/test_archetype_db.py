from pathlib import Path

from metagame.archetype_db import ArchetypeDB
from metagame.replay_parse import ParsedMatch


def _match(cards: set[int]) -> ParsedMatch:
    return ParsedMatch(player_revealed_cards={0: cards}, action_trace=[], result=0)


def test_similar_decks_merge_into_one_archetype():
    db = ArchetypeDB()
    db.update([_match({1, 2, 3, 4, 5}), _match({1, 2, 3, 4, 6})])
    assert len(db.archetypes) == 1
    arche = next(iter(db.archetypes.values()))
    assert arche.match_count == 2


def test_dissimilar_decks_create_separate_archetypes():
    db = ArchetypeDB()
    db.update([_match({1, 2, 3, 4, 5}), _match({100, 200, 300, 400, 500})])
    assert len(db.archetypes) == 2


def test_sample_prior_returns_full_size_decks():
    db = ArchetypeDB()
    db.update([_match({1, 2, 3})])
    decks = db.sample_prior(n=3, deck_size=60)
    assert len(decks) == 3
    for deck in decks:
        assert len(deck) == 60


def test_save_and_load_roundtrip(tmp_path: Path):
    db = ArchetypeDB()
    db.update([_match({1, 2, 3}), _match({10, 20, 30})])
    path = tmp_path / "archetype_db.json"
    db.save(path)

    loaded = ArchetypeDB.load(path)
    assert loaded.total_matches == db.total_matches
    assert len(loaded.archetypes) == len(db.archetypes)
