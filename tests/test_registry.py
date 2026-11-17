import pytest

from etl.registry import build_registry, check_groups, decide, relative_path

ROOT = "/Volumes/dld/raw/landing"
PART_1 = "extract-2/transactions_2026-08-21_18-30-31_0001.csv"
PART_2 = "extract-2/transactions_2026-08-21_18-30-31_0002.csv"
XLSX = "extract-2/buildings_2026-08-21_17-25-37_0001.xlsx"
CSV = "extract-1/Buildings.csv"


# relative_path cuts the root and raises for a path outside it
def test_relative_path_good():
    assert relative_path(ROOT + "/landing/transactions-2026-08-24.csv", ROOT) == "landing/transactions-2026-08-24.csv"


def test_relative_path_bad():
    with pytest.raises(ValueError):
        relative_path("/Volumes/dld/raw/other/file.csv", ROOT)


# decide returns the right action for each of the four rules
def test_decide_four_rules():
    registry = {"a.csv": "h1"}
    assert decide("a.csv", "h1", registry)[0] == "skip"
    assert decide("a.csv", "h2", registry)[0] == "refuse"
    assert decide("b.csv", "h1", registry)[0] == "refuse"
    assert decide("b.csv", "h2", registry)[0] == "load"


# build_registry builds the dict and raises on a repeated path
def test_build_registry():
    assert build_registry([("a.csv", "h1"), ("b.csv", "h2")]) == {"a.csv": "h1", "b.csv": "h2"}
    with pytest.raises(ValueError):
        build_registry([("a.csv", "h1"), ("a.csv", "h2")])


# check_groups accepts a complete set and refuses a missing part, a lone part 2 and a gap
def test_check_groups_complete():
    assert check_groups([PART_1, PART_2, XLSX, CSV]) == {}


def test_check_groups_missing_part_2():
    assert list(check_groups([PART_1, XLSX, CSV])) == [PART_1]


def test_check_groups_only_part_2():
    assert list(check_groups([PART_2])) == [PART_2]


def test_check_groups_gap():
    stem = "extract-2/transactions_2026-08-21_18-30-31"
    result = check_groups(
        [stem + "_0001.csv", stem + "_0003.csv"],
        expected_parts={stem: 2},
    )
    assert set(result) == {stem + "_0001.csv", stem + "_0003.csv"}
    assert "gap" in result[stem + "_0001.csv"]


# an unknown stem expects one file, so two parts of it are refused
def test_check_groups_unknown_stem_with_two_parts():
    result = check_groups(["x/file_0001.csv", "x/file_0002.csv"])
    assert len(result) == 2