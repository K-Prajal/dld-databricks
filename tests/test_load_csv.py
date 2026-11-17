from etl.load_csv import plan_files, build_glob

T = {
    "a/one.csv": "t1",
    "b/x_0001.csv": "t2",
    "b/x_0002.csv": "t2",
}


# Unknown file is refused and never hashed
def test_unknown_refused():
    def boom(p):
        raise AssertionError("hashed")
    plan = plan_files(["z.csv"], boom, {}, T)
    assert plan["z.csv"] == ("refuse", "file not in CSV_TARGETS")


# Incomplete group is refused and never hashed
def test_group_refused_without_hashing():
    def boom(p):
        raise AssertionError("hashed")
    plan = plan_files(["b/x_0001.csv"], boom, {}, T, {"b/x": 2})
    assert plan["b/x_0001.csv"][0] == "refuse"


# New file loads, registered same file skips
def test_load_and_skip():
    plan = plan_files(["a/one.csv"], lambda p: "h1", {}, T)
    assert plan["a/one.csv"][0] == "load"
    plan = plan_files(["a/one.csv"], lambda p: "h1", {"a/one.csv": "h1"}, T)
    assert plan["a/one.csv"][0] == "skip"


# Glob is the exact name for one file and a brace list for two
def test_glob():
    assert build_glob(["a/one.csv"]) == "one.csv"
    assert build_glob(["b/x_0002.csv", "b/x_0001.csv"]) == "{x_0001.csv,x_0002.csv}"