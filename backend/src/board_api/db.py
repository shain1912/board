"""Showcase storage: Postgres when DATABASE_URL is set (production), otherwise local SQLite."""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
IS_PG = bool(DATABASE_URL)
SQLITE_PATH = Path(os.environ.get("BOARD_DB", Path(__file__).resolve().parents[2] / "board.db"))
KST = timezone(timedelta(hours=9))

# Fields every showcase post must have (besides id/timestamps).
POST_FIELDS = ("title", "author", "description", "github_url", "deploy_url", "demo_url")

_PK = "SERIAL PRIMARY KEY" if IS_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
SCHEMA = [
    f"""CREATE TABLE IF NOT EXISTS posts (
        id            {_PK},
        title         TEXT    NOT NULL,
        author        TEXT    NOT NULL,
        description   TEXT    NOT NULL,
        github_url    TEXT    NOT NULL,
        deploy_url    TEXT    NOT NULL,
        demo_url      TEXT    NOT NULL,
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
    f"""CREATE TABLE IF NOT EXISTS presentations (
        id            {_PK},
        title         TEXT    NOT NULL,
        post_ids      TEXT    NOT NULL,
        current_index INTEGER NOT NULL DEFAULT 0,
        started_at    DOUBLE PRECISION,
        finished      INTEGER NOT NULL DEFAULT 0,
        duration_sec  INTEGER NOT NULL DEFAULT 300,
        password_hash TEXT,
        created_at    TEXT    NOT NULL
    )""",
]
# 발표자료(선택): slides_url은 외부 링크, slides_html은 올린 웹 슬라이드덱 파일 내용.
ADDED_COLUMNS = [("posts", "slides_url", "TEXT"), ("posts", "slides_html", "TEXT")]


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
        for table, col, kind in ADDED_COLUMNS:
            if IS_PG:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {col} {kind}")
            elif col not in {r["name"] for r in conn.all(f"PRAGMA table_info({table})")}:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {kind}")


def list_posts(q: str = "", page: int = 1, per_page: int = 12) -> tuple[list[dict], int]:
    where, params = "", []
    if q:
        op = "ILIKE" if IS_PG else "LIKE"
        where = f"WHERE p.title {op} ? OR p.description {op} ? OR p.author {op} ?"
        like = f"%{q}%"
        params = [like, like, like]
    with connect() as conn:
        total = conn.one(f"SELECT COUNT(*) AS n FROM posts p {where}", params)["n"]
        rows = conn.all(
            f"""SELECT p.id, p.title, p.author, p.description, p.github_url, p.deploy_url, p.demo_url,
                       p.views, p.created_at, p.slides_url,
                       CASE WHEN p.slides_html IS NULL THEN 0 ELSE 1 END AS has_slides_file,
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
        post["has_slides_file"] = 1 if post.pop("slides_html", None) is not None else 0
        post["comments"] = conn.all("SELECT * FROM comments WHERE post_id = ? ORDER BY id", [post_id])
    if not with_secret:
        post.pop("password_hash", None)
    return post


def create_post(fields: dict, password_hash: str | None = None) -> int:
    now = _now()
    cols = [*POST_FIELDS, "slides_url", "password_hash", "created_at", "updated_at"]
    values = [fields[f] for f in POST_FIELDS] + [fields.get("slides_url") or None, password_hash, now, now]
    with connect() as conn:
        return conn.one(
            f"INSERT INTO posts ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) RETURNING id",
            values,
        )["id"]


def update_post(post_id: int, fields: dict) -> bool:
    changes = {k: v for k, v in fields.items() if k in (*POST_FIELDS, "slides_url") and v is not None}
    if changes.get("slides_url") == "":
        changes["slides_url"] = None
    sets = ", ".join(f"{k} = ?" for k in changes)
    with connect() as conn:
        cur = conn.execute(
            f"UPDATE posts SET {sets + ', ' if sets else ''}updated_at = ? WHERE id = ?",
            [*changes.values(), _now(), post_id],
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


# ---------- 발표자료 ----------

def get_slides(post_id: int) -> dict | None:
    with connect() as conn:
        return conn.one("SELECT id, slides_url, slides_html FROM posts WHERE id = ?", [post_id])


def set_slides(post_id: int, html: str | None, url: str | None) -> None:
    """파일과 링크 중 하나만 둔다(둘 다 None이면 발표자료를 지운다)."""
    with connect() as conn:
        conn.execute("UPDATE posts SET slides_html = ?, slides_url = ?, updated_at = ? WHERE id = ?",
                     [html, url, _now(), post_id])


def posts_brief(ids: list[int]) -> dict[int, dict]:
    if not ids:
        return {}
    with connect() as conn:
        rows = conn.all(
            f"""SELECT id, title, author, description, github_url, deploy_url, demo_url, slides_url,
                       CASE WHEN slides_html IS NULL THEN 0 ELSE 1 END AS has_slides_file
                FROM posts WHERE id IN ({', '.join('?' * len(ids))})""", ids)
    return {r["id"]: r for r in rows}


def all_post_ids() -> list[int]:
    with connect() as conn:
        return [r["id"] for r in conn.all("SELECT id FROM posts ORDER BY id")]


# ---------- 발표회 ----------

def _pres(row: dict | None) -> dict | None:
    if row is not None:
        row["post_ids"] = json.loads(row["post_ids"])
    return row


def create_presentation(title: str, post_ids: list[int], duration_sec: int, password_hash: str | None) -> int:
    with connect() as conn:
        return conn.one(
            """INSERT INTO presentations (title, post_ids, current_index, started_at, finished, duration_sec,
                                          password_hash, created_at)
               VALUES (?, ?, 0, NULL, 0, ?, ?, ?) RETURNING id""",
            [title, json.dumps(post_ids), duration_sec, password_hash, _now()])["id"]


def get_presentation(pres_id: int) -> dict | None:
    with connect() as conn:
        return _pres(conn.one("SELECT * FROM presentations WHERE id = ?", [pres_id]))


def list_presentations(limit: int = 30) -> list[dict]:
    with connect() as conn:
        return [_pres(r) for r in conn.all("SELECT * FROM presentations ORDER BY id DESC LIMIT ?", [limit])]


def update_presentation(pres_id: int, **fields) -> None:
    if "post_ids" in fields:
        fields["post_ids"] = json.dumps(fields["post_ids"])
    sets = ", ".join(f"{k} = ?" for k in fields)
    with connect() as conn:
        conn.execute(f"UPDATE presentations SET {sets} WHERE id = ?", [*fields.values(), pres_id])


def delete_presentation(pres_id: int) -> bool:
    with connect() as conn:
        return conn.execute("DELETE FROM presentations WHERE id = ?", [pres_id]).rowcount > 0


def now_ts() -> float:
    return time.time()
