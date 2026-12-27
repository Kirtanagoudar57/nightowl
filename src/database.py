"""Phase 3 & Production: Environment-Based PostgreSQL Configuration, Health Check, and Bulk Loader."""

import os
from pathlib import Path
from dotenv import load_dotenv
import psycopg
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

load_dotenv()

PROCESSED_DIR = Path("data/processed")
SQL_DIR = Path("sql")

REQUIRED_TABLES = [
    "city_mapping",
    "cost_sheet",
    "customers",
    "data_quality_report",
    "experiment_assignments",
    "orders",
    "riders",
    "stores",
]
REQUIRED_VIEWS = ["v_delivered_orders_enriched"]


def get_database_url() -> str:
    """Resolve DATABASE_URL with priority: Streamlit Secrets -> Environment/.env."""
    try:
        import streamlit as st
        if "DATABASE_URL" in st.secrets:
            return str(st.secrets["DATABASE_URL"])
    except Exception:
        pass

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL in Streamlit Cloud Secrets or a local .env file."
        )
    return database_url


def get_sqlalchemy_url() -> str:
    """Return a SQLAlchemy-compatible postgresql+psycopg URL string."""
    url = make_url(get_database_url())
    if url.drivername in ("postgresql", "postgres", "postgresql+psycopg2"):
        url = url.set(drivername="postgresql+psycopg")
    return url.render_as_string(hide_password=False)


def build_engine() -> Engine:
    """Create a SQLAlchemy Engine with psycopg3, pooling, and SSL for non-local hosts."""
    url = make_url(get_database_url())
    if url.drivername in ("postgresql", "postgres", "postgresql+psycopg2"):
        url = url.set(drivername="postgresql+psycopg")

    is_local = (url.host or "").lower() in ("localhost", "127.0.0.1", "::1")
    connect_args = {} if is_local else {"sslmode": "require"}

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        connect_args=connect_args,
    )


def check_database_health(engine: Engine) -> dict:
    """Verify DB connectivity, current database/schema, and required tables/views without exposing credentials."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_name = conn.execute(text("SELECT current_database()")).scalar()
            schema_name = conn.execute(text("SELECT current_schema()")).scalar()

            rows = conn.execute(
                text(
                    """
                    SELECT table_name, table_type
                    FROM information_schema.tables
                    WHERE table_schema = :schema
                    """
                ),
                {"schema": schema_name},
            ).fetchall()

        existing_tables = {r[0] for r in rows if r[1] == "BASE TABLE"}
        existing_views = {r[0] for r in rows if r[1] == "VIEW"}

        missing_tables = [t for t in REQUIRED_TABLES if t not in existing_tables]
        missing_views = [v for v in REQUIRED_VIEWS if v not in existing_views]

        ok = (len(missing_tables) == 0) and (len(missing_views) == 0)
        return {
            "ok": ok,
            "database": db_name,
            "schema": schema_name,
            "tables_found": len(REQUIRED_TABLES) - len(missing_tables),
            "tables_expected": len(REQUIRED_TABLES),
            "views_found": len(REQUIRED_VIEWS) - len(missing_views),
            "views_expected": len(REQUIRED_VIEWS),
            "missing_tables": missing_tables,
            "missing_views": missing_views,
            "error": None if ok else "Required tables or views are missing.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "database": None,
            "schema": None,
            "tables_found": 0,
            "tables_expected": len(REQUIRED_TABLES),
            "views_found": 0,
            "views_expected": len(REQUIRED_VIEWS),
            "missing_tables": REQUIRED_TABLES,
            "missing_views": REQUIRED_VIEWS,
            "error": f"Database connection failed ({type(exc).__name__}). Check DATABASE_URL configuration and SSL settings.",
        }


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
    """Load cleaned CSVs into the configured DATABASE_URL target."""
    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    url = make_url(get_database_url())
    pg_dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)

    with psycopg.connect(pg_dsn) as conn:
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

    engine = build_engine()
    print("Health check:", check_database_health(engine))


if __name__ == "__main__":
    setup_and_load()
