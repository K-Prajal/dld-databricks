import pytest

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from etl.migrate import check_migration, split_statements, file_sha256, verify_applied, list_migrations
def test_split_ignores_comment_lines():
    sql = "-- a comment;\nCREATE SCHEMA a;\nCREATE SCHEMA b;\n"
    assert split_statements(sql) == ["CREATE SCHEMA a", "CREATE SCHEMA b"]

def test_verify_refuses_an_edited_file_with_fake_hash(tmp_path):
    f = tmp_path / "001_a.sql"
    f.write_text("CREATE SCHEMA a;")
    applied = {"001_a.sql": 'file_hash'}      
    with pytest.raises(RuntimeError):          
        verify_applied([f], applied)

def test_verify_refuses_an_edited_file_after_real_hash(tmp_path):
    f = tmp_path / "001_a.sql"
    f.write_text("CREATE SCHEMA a;")                 # the original
    applied = {f.name: file_sha256(f)}               # ledger records the ORIGINAL's hash
    f.write_text("CREATE SCHEMA a; -- edited")       # then the file changes
    with pytest.raises(RuntimeError):
        verify_applied([f], applied)

def test_verify_accepts_an_unchanged_file(tmp_path):
    f = tmp_path / "001_a.sql"
    f.write_text("CREATE SCHEMA a;")
    applied = {f.name: file_sha256(f)}              # which function gives the real hash?
    assert verify_applied([f], applied) is None                    # call verify_applied here

def test_matching_hashes_are_accepted():
    assert check_migration("001_schemas.sql", "h1", "h1") is None

def test_different_hashes_are_refused():
    with pytest.raises(RuntimeError):
        check_migration("004_meta.sql", "h1", "h2")

def test_verify_refuses_a_missing_file():
    applied = {"001_a.sql": "any-hash"}         # does this value matter here? what would you put?
    with pytest.raises(RuntimeError):                    # which tool, which error?
        verify_applied([], applied)

def test_list_migrations_returns_only_sql_in_order(tmp_path):
    (tmp_path / "04.sql").write_text("x")    # create files OUT of order
    (tmp_path / "02.sql").write_text("x")
    (tmp_path / "README.md").write_text("x")    # a decoy that must be skipped
    result = list_migrations(str(tmp_path))          # string path
    assert [p.name for p in result] == ["02.sql", "04.sql"]   # expected names, in order

