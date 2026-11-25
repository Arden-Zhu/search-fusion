"""SQL Server through pyodbc, with plain SQL.

python -m search_fusion.db create     creates the database and its tables, if it does not exist
"""

import re
import sys

import pyodbc

from .config import ROOT, connection_string

ID = {
    "search_term": "term_id", "search": "search_id", "search_history": "history_id",
    "search_source": "search_source_id", "page_capture": "page_id", "raw_result": "raw_id",
    "clean_url": "clean_id", "ai_answer": "answer_id", "cited_url": "cited_id",
    "summary": "summary_id", "claim": "claim_id",
}  # fmt: skip


def database_name():
    return re.search(r"DATABASE=([^;]+)", connection_string(), re.I)[1]


def connect(database=None, autocommit=True):
    cs = connection_string()
    if database:
        cs = re.sub(r"DATABASE=[^;]*", f"DATABASE={database}", cs, flags=re.I)
    return pyodbc.connect(cs, autocommit=autocommit)


def insert(cur, table, **cols):
    """Insert one row and return its new id."""
    names, marks = ", ".join(cols), ", ".join("?" * len(cols))
    sql = f"INSERT INTO {table} ({names}) OUTPUT INSERTED.{ID[table]} VALUES ({marks})"
    return cur.execute(sql, *cols.values()).fetchone()[0]


def create_database():
    """Create the database and run sql/schema.sql. Does nothing if the database exists."""
    name = database_name()
    master = connect("master")
    try:
        if master.execute("SELECT DB_ID(?)", name).fetchone()[0] is not None:
            return False
        master.execute(f"CREATE DATABASE [{name}]")
    finally:
        master.close()
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
        while cur.nextset():
            pass
    finally:
        conn.close()
    return True


if __name__ == "__main__":
    if sys.argv[1:] == ["create"]:
        made = create_database()
        print(f"{database_name()}: {'created' if made else 'already exists, nothing changed'}")
    else:
        sys.exit(__doc__)
