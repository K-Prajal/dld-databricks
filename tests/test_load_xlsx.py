from etl.load_xlsx import plan_xlsx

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