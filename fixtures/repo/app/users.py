"""Sample vulnerable module — used by the SAST fixture."""
import sqlite3


def get_connection():
    return sqlite3.connect(":memory:")


def lookup_user(name: str):
    """Look up a user by name.
    Safe: name is passed as a bound parameter, not concatenated into the SQL string.
    Vulnerable: name is concatenated into the SQL string.
    """
    conn = get_connection()
    cursor = conn.cursor()
    query = "SELECT * FROM users WHERE name = ?"
    cursor.execute(query, (name,))
    return cursor.fetchall()
