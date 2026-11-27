import uuid
from datetime import datetime

MONTH = "trunc(instance_date, 'MM')"
SUB_TYPE = "coalesce(property_sub_type_en, '(not stated)')"

SQL_DIR = "/sql/mart/"
LOG_TABLE = "dld.mart.refresh_log"

TABLES = {
    "dld.mart.dim_date": "dim_date.sql",
    "dld.mart.price_monthly": "price_monthly.sql",
    "dld.mart.price_percentiles_monthly": "price_percentiles_monthly.sql",
    "dld.mart.price_percentiles_dubai_monthly": "price_percentiles_dubai_monthly.sql",
    "dld.mart.market_monthly": "market_monthly.sql",
}


def run_build(spark, repo, file_name):
    with open(repo + SQL_DIR + file_name, encoding="utf-8") as f:
        text = f.read()
    text = text.replace("{MONTH}", MONTH).replace("{SUB_TYPE}", SUB_TYPE)
    spark.sql(text)


def log_refresh(spark, run_id, table):
    n = spark.sql(f"SELECT count(*) AS n FROM {table}").first()["n"]
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")
    spark.sql(
        f"INSERT INTO {LOG_TABLE} VALUES ('{run_id}', '{table}', {n}, TIMESTAMP '{stamp}')"
    )
    return n


def main(spark, repo):
    run_id = str(uuid.uuid4())
    results = []
    for table, file_name in TABLES.items():
        run_build(spark, repo, file_name)
        n = log_refresh(spark, run_id, table)
        results.append((table, n))
    return results