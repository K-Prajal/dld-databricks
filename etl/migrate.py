import hashlib
from pathlib import Path

def list_migrations(sql_dir):
    return sorted(Path(sql_dir).glob("*.sql"))

LEDGER = "dld.meta.schema_migration"
def get_applied(spark):
    rows = spark.sql(f"SELECT file_name, file_hash FROM {LEDGER}").collect()
    names = [row["file_name"] for row in rows]
    if len(names) != len(set(names)):
        raise RuntimeError("Ledger has duplicate file names.")
    return {row["file_name"]: row["file_hash"] for row in rows}

def check_migration(file_name, stored_hash, current_hash):
    if stored_hash != current_hash:
        raise RuntimeError(f"Migration file '{file_name}' was edited after it ran.")   

def file_sha256(path):
    data = Path(path).read_bytes()
    return hashlib.sha256(data).hexdigest()

def verify_applied(files, applied):
    disk = {p.name for p in files}
    for name in applied:
        if name not in disk:
            raise RuntimeError(f"Migration file '{name}' is missing.")
    for p in files:
        if p.name in applied:
            check_migration(p.name, applied[p.name], file_sha256(p))

def split_statements(sql_text):
    lines = sql_text.splitlines()
    kept = [line for line in lines if not line.strip().startswith("--")]
    cleaned = "\n".join(line.strip() for line in kept)
    pieces = cleaned.split(";")                       
    return [piece.strip() for piece in pieces if piece.strip()]

def apply_migration(spark, path):
    path = Path(path)
    print(f"Applying {path.name}")
    data = path.read_bytes()
    file_hash = hashlib.sha256(data).hexdigest()
    sql_text = data.decode("utf-8")
    for stmt in split_statements(sql_text):
        spark.sql(stmt)
    spark.sql(
        f"INSERT INTO {LEDGER} (file_name, file_hash, applied_at) "
        "VALUES (:name, :h, current_timestamp())",
        args={"name": path.name, "h": file_hash},
    )

def main(spark, sql_dir):
    files = list_migrations(sql_dir)
    applied = get_applied(spark)
    verify_applied(files, applied)
    new_files = [p for p in files if p.name not in applied]
    for p in new_files:
        apply_migration(spark, p)
    print(f"Migrations applied this run: {len(new_files)}")
    