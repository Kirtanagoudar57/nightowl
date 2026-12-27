"""Phase 3: PostgreSQL Database Setup and Fast Bulk Loader."""

import os
from pathlib import Path
import psycopg
from sqlalchemy import create_engine, text

PROCESSED_DIR = Path("data/processed")
SQL_DIR = Path("sql")

PG_HOST = os.getenv("PGHOST", "localhost")
PG_PORT = os.getenv("PGPORT", "5432")
PG_USER = os.getenv("PGUSER", "postgres")
PG_PASSWORD = os.getenv("PGPASSWORD", "")
PG_DB = os.getenv("PGDATABASE", "zippto_night_owl")


def get_dsn(dbname: str = PG_DB) -> str:
    pw = f" password={PG_PASSWORD}" if PG_PASSWORD else ""
    return f"host={PG_HOST} port={PG_PORT} dbname={dbname} user={PG_USER}{pw}"


def get_sqlalchemy_url(dbname: str = PG_DB) -> str:
    auth = f"{PG_USER}:{PG_PASSWORD}@" if PG_PASSWORD else f"{PG_USER}@"
    return f"postgresql+psycopg://{auth}{PG_HOST}:{PG_PORT}/{dbname}"


def create_database_if_needed():
    with psycopg.connect(get_dsn("postgres"), autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (PG_DB,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE DATABASE "{PG_DB}"')
                print(f"Created database {PG_DB}")
            else:
                print(f"Database {PG_DB} already exists.")


def copy_csv(conn: psycopg.Connection, csv_path: Path, table_name: str, columns: list[str] | None = None):
    if columns is None:
        with open(csv_path, "r", encoding="utf-8") as f:
            header = f.readline().strip()
        columns = [c.strip() for c in header.split(",")]
    cols_sql = f"({', '.join(columns)})"
    copy_sql = f"COPY {table_name} {cols_sql} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '')"
    with conn.cursor() as cur:
        with cur.copy(copy_sql) as copy:
            with open(csv_path, "rb") as f:
                while chunk := f.read(65536):
                    copy.write(chunk)
    print(f"Loaded {csv_path.name} -> {table_name}")


def setup_and_load():
    create_database_if_needed()
    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")

    with psycopg.connect(get_dsn(PG_DB)) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
        conn.commit()
        print("Executed schema.sql successfully.")

        copy_csv(conn, PROCESSED_DIR / "cleaned_stores.csv", "stores")
        copy_csv(conn, PROCESSED_DIR / "cleaned_riders.csv", "riders")
        copy_csv(conn, PROCESSED_DIR / "cleaned_customers.csv", "customers")
        copy_csv(conn, PROCESSED_DIR / "cleaned_experiment_assignment.csv", "experiment_assignments")
        copy_csv(conn, PROCESSED_DIR / "cleaned_costs.csv", "cost_sheet")
        copy_csv(conn, PROCESSED_DIR / "city_mapping.csv", "city_mapping")
        copy_csv(
            conn,
            PROCESSED_DIR / "data_quality_report.csv",
            "data_quality_report",
            columns=["issue", "rows_before", "rows_affected", "fix_applied", "rows_after"],
        )
        copy_csv(conn, PROCESSED_DIR / "cleaned_orders.csv", "orders")
        conn.commit()

    # Run validation queries
    print("\nRunning post-load validation queries...")
    engine = create_engine(get_sqlalchemy_url())
    val_sql = (SQL_DIR / "data_quality.sql").read_text(encoding="utf-8")
    with engine.connect() as conn:
        for stmt in [s.strip() for s in val_sql.split(";") if s.strip() and not s.strip().startswith("--")]:
            res = conn.execute(text(stmt))
            rows = res.fetchall()
            print(f"\nQuery result ({len(rows)} rows):")
            for r in rows:
                print(" ", tuple(r))


if __name__ == "__main__":
    setup_and_load()
