"""Sample vulnerable module — used by the SAST fixture."""
import sqlite3


def get_connection():
    return sqlite3.connect(":memory:")


def lookup_user(name: str):
    """Look up a user by name.

    Vulnerable: name is concatenated into the SQL string.
    """
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT * FROM users WHERE name = '" + name + "'"
    cursor.execute(query)
    return cursor.fetchall()
