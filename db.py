import datetime
import sqlite3

tables: list[str] = ["messages", "writings"]


def create_conn():
    return sqlite3.connect("database.sqlite")


def create_table() -> None:
    conn = create_conn()
    cursor = conn.cursor()
    for table in tables:
        cursor.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {table} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username VARCHAR(15) NOT NULL,
                date DATE NOT NULL,
                content TEXT NOT NULL
            )
            """
        )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            number TEXT NOT NULL,
            name TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0,
            content TEXT NOT NULL DEFAULT ''
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slug TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            url TEXT,
            github TEXT,
            thumbnail TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def get_all(table: str):
    conn = create_conn()
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM {table} ORDER BY id DESC")
    data = cursor.fetchall()
    conn.close()
    return data


def get_post(table: str, post_id: int):
    conn = create_conn()
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM {table} WHERE id=?", (post_id,))
    post = cursor.fetchone()
    conn.close()
    return post


def create_post(table: str, username: str, content: str) -> None:
    conn = create_conn()
    cursor = conn.cursor()
    today: str = datetime.datetime.now().strftime("%d-%b-%y")
    cursor.execute(
        f"INSERT INTO {table} (username, date, content) VALUES (?, ?, ?)",
        (username, today, content),
    )
    conn.commit()
    conn.close()


def update_post(table: str, post_id: int, username: str, content: str) -> None:
    conn = create_conn()
    cursor = conn.cursor()
    cursor.execute(
        f"UPDATE {table} SET username=?, content=? WHERE id=?",
        (username, content, post_id),
    )
    conn.commit()
    conn.close()


def delete_post(table: str, post_id: int) -> None:
    conn = create_conn()
    cursor = conn.cursor()
    cursor.execute(f"DELETE FROM {table} WHERE id=?", (post_id,))
    conn.commit()
    conn.close()


# --- Courses & projects (rows returned as dicts) ---

ITEM_FIELDS = {
    "courses": ["slug", "number", "name", "enabled", "content"],
    "projects": ["slug", "name", "description", "url", "github", "thumbnail"],
}
ITEM_ORDER = {"courses": "number", "projects": "id DESC"}


def _dict_conn():
    conn = create_conn()
    conn.row_factory = sqlite3.Row
    return conn


def get_items(table: str) -> list[dict]:
    conn = _dict_conn()
    rows = conn.execute(f"SELECT * FROM {table} ORDER BY {ITEM_ORDER[table]}").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_item(table: str, column: str, value) -> dict | None:
    assert column in ("id", "slug")
    conn = _dict_conn()
    row = conn.execute(f"SELECT * FROM {table} WHERE {column}=?", (value,)).fetchone()
    conn.close()
    return dict(row) if row else None


def save_item(table: str, data: dict, item_id: int | None = None) -> None:
    """Insert a new row, or update row item_id. Raises sqlite3.IntegrityError on duplicate slug."""
    fields = ITEM_FIELDS[table]
    values = [data[f] for f in fields]
    conn = create_conn()
    try:
        if item_id is None:
            marks = ", ".join("?" for _ in fields)
            conn.execute(f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({marks})", values)
        else:
            sets = ", ".join(f"{f}=?" for f in fields)
            conn.execute(f"UPDATE {table} SET {sets} WHERE id=?", values + [item_id])
        conn.commit()
    finally:
        conn.close()
