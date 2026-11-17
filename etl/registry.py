import hashlib
import re

# Constants: table name, hash chunk size, part-number pattern, expected parts per stem
REGISTRY_TABLE = "dld.meta.file_registry"
CHUNK_BYTES = 8 * 1024 * 1024
PART_PATTERN = re.compile(r"^(.*)_(\d{4})\.[^./]+$")
EXPECTED_PARTS = {"extract-2/transactions_2026-08-21_18-30-31": 2}


# Cuts the root off a full path to get the registry key, and raises if the file is not under the root
def relative_path(full_path, root):
    prefix = root.rstrip("/") + "/"
    if not full_path.startswith(prefix):
        raise ValueError("Path is not under the root: " + full_path)
    return full_path[len(prefix):]


# Hashes a file in chunks so a 568 MB file never has to fit in memory
def file_sha256(full_path, chunk_bytes=CHUNK_BYTES):
    h = hashlib.sha256()
    with open(full_path, "rb") as f:
        while True:
            chunk = f.read(chunk_bytes)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


# Builds {path: hash} from pairs and raises if a path appears twice
def build_registry(pairs):
    registry = {}
    for path, file_hash in pairs:
        if path in registry:
            raise ValueError("Path registered twice: " + path)
        registry[path] = file_hash
    return registry


# Reads the registry table (about 15 rows) into a dict, writes nothing
def get_registry(spark, table=REGISTRY_TABLE):
    rows = spark.table(table).select("file_name", "file_hash").collect()
    return build_registry((r.file_name, r.file_hash) for r in rows)


# Applies the four registry rules and returns (action, reason)
def decide(path, file_hash, registry):
    if path in registry:
        if registry[path] == file_hash:
            return "skip", "path and hash already registered"
        return "refuse", "path registered with a different hash"
    if file_hash in set(registry.values()):
        return "refuse", "same hash already registered under another path"
    return "load", "new path and new hash"


# Inserts one registry row, called only after a successful load, refuses a path already registered
def register_file(spark, relative_path, file_hash, table=REGISTRY_TABLE):
    if relative_path in get_registry(spark, table):
        raise ValueError("Path already registered: " + relative_path)
    spark.sql(
        f"INSERT INTO {table} (file_name, file_hash, registered_at) "
        "VALUES (:p, :h, current_timestamp())",
        args={"p": relative_path, "h": file_hash},
    )


# Splits a path into stem and 4-digit part number, or (path, None) if it has no part number
def split_part(path):
    m = PART_PATTERN.match(path)
    if m is None:
        return path, None
    return m.group(1), int(m.group(2))


# Uses names only to refuse every file of a group with a missing part or a gap, returns {path: reason}
def check_groups(relative_paths, expected_parts=EXPECTED_PARTS):
    groups = {}
    for p in relative_paths:
        stem, part = split_part(p)
        groups.setdefault(stem, []).append((part, p))
    refused = {}
    for stem, items in groups.items():
        want = expected_parts.get(stem, 1)
        numbers = sorted(n for n, _ in items if n is not None)
        if len(items) != want:
            reason = f"group {stem} has {len(items)} files, expected {want}"
        elif numbers and numbers != list(range(1, len(numbers) + 1)):
            reason = f"group {stem} has a gap in part numbers {numbers}"
        else:
            continue
        for _, p in items:
            refused[p] = reason
    return refused