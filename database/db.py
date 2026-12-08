"""Small helper functions around sqlite3.

All SQL lives behind these helpers, so adding MySQL later mainly means
changing this file and the schema.
"""
import sqlite3
from contextlib import contextmanager

import config
from database.models import SCHEMA, TABLES


@contextmanager
def connect():
    connection = sqlite3.connect(config.DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    config.ensure_folders()
    with connect() as connection:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)


def _check_table(table):
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")


def insert(table, values):
    _check_table(table)
    columns = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    with connect() as connection:
        cursor = connection.execute(
            f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(values.values()))
        return cursor.lastrowid


def insert_many(table, rows):
    _check_table(table)
    if not rows:
        return
    columns = list(rows[0])
    sql = (f"INSERT INTO {table} ({', '.join(columns)}) "
           f"VALUES ({', '.join('?' for _ in columns)})")
    with connect() as connection:
        connection.executemany(sql, [[row[c] for c in columns] for row in rows])


def query(sql, params=()):
    with connect() as connection:
        return [dict(row) for row in connection.execute(sql, params).fetchall()]


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def update(table, row_id, values):
    _check_table(table)
    changes = ", ".join(f"{column} = ?" for column in values)
    with connect() as connection:
        connection.execute(f"UPDATE {table} SET {changes} WHERE id = ?",
                           [*values.values(), row_id])


def delete(table, row_id):
    _check_table(table)
    with connect() as connection:
        connection.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
