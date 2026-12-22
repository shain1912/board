"""Board storage: Postgres when DATABASE_URL is set (production), otherwise local SQLite."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
IS_PG = bool(DATABASE_URL)
SQLITE_PATH = Path(os.environ.get("BOARD_DB", Path(__file__).resolve().parents[2] / "board.db"))
KST = timezone(timedelta(hours=9))

_PK = "SERIAL PRIMARY KEY" if IS_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
SCHEMA = [
    f"""CREATE TABLE IF NOT EXISTS posts (
        id            {_PK},
        title         TEXT    NOT NULL,
        content       TEXT    NOT NULL,
        author        TEXT    NOT NULL,
        password_hash TEXT,
        views         INTEGER NOT NULL DEFAULT 0,
        created_at    TEXT    NOT NULL,
        updated_at    TEXT    NOT NULL
    )""",
    f"""CREATE TABLE IF NOT EXISTS comments (
        id         {_PK},
        post_id    INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
        author     TEXT    NOT NULL,
        content    TEXT    NOT NULL,
        created_at TEXT    NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_comments_post ON comments(post_id)",
]


def _now() -> str:
    return datetime.now(KST).replace(tzinfo=None).isoformat(timespec="seconds")


class _Conn:
    """Tiny wrapper so the same SQL (with ? placeholders) runs on SQLite and Postgres."""

    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql: str, params=()):
        if IS_PG:
            sql = sql.replace("?", "%s")
        cur = self.raw.cursor()
        cur.execute(sql, list(params))
        return cur

    def one(self, sql: str, params=()) -> dict | None:
        row = self.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def all(self, sql: str, params=()) -> list[dict]:
        return [dict(r) for r in self.execute(sql, params).fetchall()]


@contextmanager
def connect():
    if IS_PG:
        import psycopg
        from psycopg.rows import dict_row

        raw = psycopg.connect(DATABASE_URL, row_factory=dict_row, prepare_threshold=None)
    else:
        raw = sqlite3.connect(SQLITE_PATH)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys = ON")
    try:
        yield _Conn(raw)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def init_db() -> None:
    with connect() as conn:
        for stmt in SCHEMA:
            conn.execute(stmt)


def list_posts(q: str = "", page: int = 1, per_page: int = 15) -> tuple[list[dict], int]:
    where, params = "", []
    if q:
        op = "ILIKE" if IS_PG else "LIKE"
        where = f"WHERE p.title {op} ? OR p.content {op} ? OR p.author {op} ?"
        like = f"%{q}%"
        params = [like, like, like]
    with connect() as conn:
        total = conn.one(f"SELECT COUNT(*) AS n FROM posts p {where}", params)["n"]
        rows = conn.all(
            f"""SELECT p.id, p.title, p.author, p.views, p.created_at,
                       (SELECT COUNT(*) FROM comments c WHERE c.post_id = p.id) AS comment_count
                FROM posts p {where}
                ORDER BY p.id DESC LIMIT ? OFFSET ?""",
            [*params, per_page, (page - 1) * per_page],
        )
    return rows, total


def get_post(post_id: int, count_view: bool = False, with_secret: bool = False) -> dict | None:
    with connect() as conn:
        if count_view:
            conn.execute("UPDATE posts SET views = views + 1 WHERE id = ?", [post_id])
        post = conn.one("SELECT * FROM posts WHERE id = ?", [post_id])
        if post is None:
            return None
        post["comments"] = conn.all("SELECT * FROM comments WHERE post_id = ? ORDER BY id", [post_id])
    if not with_secret:
        post.pop("password_hash", None)
    return post


def create_post(title: str, content: str, author: str, password_hash: str | None = None) -> int:
    now = _now()
    with connect() as conn:
        return conn.one(
            """INSERT INTO posts (title, content, author, password_hash, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?) RETURNING id""",
            [title, content, author, password_hash, now, now],
        )["id"]


def update_post(post_id: int, title: str | None = None, content: str | None = None) -> bool:
    with connect() as conn:
        cur = conn.execute(
            """UPDATE posts SET title = COALESCE(?, title), content = COALESCE(?, content),
                                updated_at = ? WHERE id = ?""",
            [title, content, _now(), post_id],
        )
        return cur.rowcount > 0


def delete_post(post_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM posts WHERE id = ?", [post_id]).rowcount > 0


def add_comment(post_id: int, author: str, content: str) -> int | None:
    with connect() as conn:
        if conn.one("SELECT id FROM posts WHERE id = ?", [post_id]) is None:
            return None
        return conn.one(
            "INSERT INTO comments (post_id, author, content, created_at) VALUES (?, ?, ?, ?) RETURNING id",
            [post_id, author, content, _now()],
        )["id"]
