"""Integrity checks for the curated forage dataset. Run: python tests/test_forage_dataset.py

This is the authority layer for every edibility/toxicity claim, so a malformed entry is a
safety bug, not a cosmetic one. These asserts fail loudly if the JSON drifts out of shape.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from forage.dataset import load as load_dataset

DS = load_dataset()

SPECIES_REQ = ("id", "common_name", "scientific_name", "edibility", "edible_part",
               "preparation", "season", "habitat", "range", "safety_caveat", "source")
TOXIC_REQ = ("id", "common_name", "scientific_name", "severity", "toxin", "why_dangerous",
             "key_id", "how_to_tell_apart", "do_not_confuse", "habitat", "range", "antidote", "source")
NE_REQ = ("id", "common_name", "scientific_name", "note", "habitat", "range", "source")


def test_required_fields_present():
    for e in DS.species:
        missing = [f for f in SPECIES_REQ if not e.get(f)]
        assert not missing, f"species {e.get('id')!r} missing {missing}"
    for e in DS.toxic_reference:
        missing = [f for f in TOXIC_REQ if not e.get(f)]
        assert not missing, f"toxic {e.get('id')!r} missing {missing}"
    for e in DS.not_edible:
        missing = [f for f in NE_REQ if not e.get(f)]
        assert not missing, f"not_edible {e.get('id')!r} missing {missing}"


def test_not_edible_is_neutral():
    # NE = neither food nor toxic; it must not carry edibility/severity/toxin fields
    # that could be misread as an endorsement or a warning.
    for e in DS.not_edible:
        for banned in ("edibility", "severity", "toxin", "edible_part"):
            assert banned not in e, f"not_edible {e['id']!r} must not have field {banned!r}"


def test_enums_within_declared_values():
    edible_ok = set(DS.meta["edibility_values"])
    severity_ok = set(DS.meta["severity_values"])
    for e in DS.species:
        assert e["edibility"] in edible_ok, f"{e['id']}: bad edibility {e['edibility']!r}"
    for e in DS.toxic_reference:
        assert e["severity"] in severity_ok, f"{e['id']}: bad severity {e['severity']!r}"


def test_ids_and_scientific_names_unique():
    entries = DS.species + DS.toxic_reference + DS.not_edible
    ids = [e["id"] for e in entries]
    sci = [e["scientific_name"].lower() for e in entries]
    assert len(ids) == len(set(ids)), "duplicate id across dataset"
    assert len(sci) == len(set(sci)), "duplicate scientific_name across dataset"


def test_every_source_is_a_url_list():
    for e in DS.species + DS.toxic_reference + DS.not_edible:
        assert isinstance(e["source"], list) and e["source"], f"{e['id']}: source must be a non-empty list"
        for u in e["source"]:
            assert u.startswith("http"), f"{e['id']}: non-URL source {u!r}"


def test_index_resolves_toxic_before_edible():
    # The safety contract: if a name is shared, the warning must win.
    for e in DS.toxic_reference:
        m = DS.match(e["scientific_name"])
        assert m and m.table == "toxic_reference", f"{e['id']} did not resolve to a warning"


def test_known_entries_resolve():
    for name, table in [("Taxus brevifolia", "toxic_reference"),
                        ("Ribes divaricatum", "species"),
                        ("Polystichum munitum", "not_edible"),
                        ("Salmonberry", "species")]:
        m = DS.match(name)
        assert m and m.table == table, f"{name} -> {m.table if m else None}, expected {table}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\nall {len(tests)} passed")
