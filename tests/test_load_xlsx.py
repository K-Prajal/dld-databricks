import zipfile
import pytest
from etl.load_xlsx import plan_xlsx, read_strict_sheet, XLSX_TARGETS, STRICT_TARGETS
T = {"a/one.xlsx": "t1"}


# Unknown file is refused and never hashed
def test_unknown_refused():
    def boom(p):
        raise AssertionError("hashed")
    plan = plan_xlsx(["z.xlsx"], boom, {}, T)
    assert plan["z.xlsx"] == ("refuse", "file not in XLSX_TARGETS")


# New file loads, registered same file skips
def test_load_and_skip():
    assert plan_xlsx(["a/one.xlsx"], lambda p: "h1", {}, T)["a/one.xlsx"][0] == "load"
    assert plan_xlsx(["a/one.xlsx"], lambda p: "h1", {"a/one.xlsx": "h1"}, T)["a/one.xlsx"][0] == "skip"


# Same path with a different hash is refused
def test_changed_file_refused():
    plan = plan_xlsx(["a/one.xlsx"], lambda p: "h2", {"a/one.xlsx": "h1"}, T)
    assert plan["a/one.xlsx"][0] == "refuse"


# Builds a tiny Strict-style xlsx in a temp folder
def make_strict(tmp_path, row2_ref="B2"):
    ns = "http://purl.oclc.org/ooxml/spreadsheetml/main"
    ss = f'<sst xmlns="{ns}"><si><t>a</t></si><si><t>b</t></si><si><t>null</t></si></sst>'
    sheet = (f'<worksheet xmlns="{ns}"><sheetData>'
             '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>'
             f'<row r="2"><c r="A2"><v>1.10</v></c><c r="{row2_ref}" t="s"><v>2</v></c></row>'
             '</sheetData></worksheet>')
    p = tmp_path / "s.xlsx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("xl/sharedStrings.xml", ss)
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return str(p)


# Header, text values and the literal null text come out as the file wrote them
def test_strict_reads_text(tmp_path):
    names, data = read_strict_sheet(make_strict(tmp_path))
    assert names == ["a", "b"]
    assert data == [["1.10", "null"]]


# A row whose column letters differ from the header row raises
def test_strict_column_mismatch_raises(tmp_path):
    with pytest.raises(RuntimeError):
        read_strict_sheet(make_strict(tmp_path, row2_ref="C2"))

# The Strict path is planned as load, an unlisted file is refused
def test_strict_routed_in_plan():
    all_t = {**XLSX_TARGETS, **STRICT_TARGETS}
    p = "extract-1/dld_residential_sale_index-open.xlsx"
    plan = plan_xlsx([p, "random.xlsx"], lambda x: "h1", {}, all_t)
    assert plan[p][0] == "load"
    assert plan["random.xlsx"][0] == "refuse"