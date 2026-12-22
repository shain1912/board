import os
import sys
import tempfile
from pathlib import Path

import pytest

# 모듈을 불러오기 전에 임시 DB와 테스트용 관리자 토큰을 정한다.
_tmp = tempfile.mkdtemp()
os.environ["BOARD_DB"] = str(Path(_tmp) / "test.db")
os.environ["BOARD_API_TOKEN"] = "test-admin-token"
os.environ.pop("DATABASE_URL", None)
os.environ.pop("POSTGRES_URL", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from board_api.api import app  # noqa: E402

ADMIN = {"Authorization": "Bearer test-admin-token"}


@pytest.fixture()
def client():
    from board_api import db

    db.init_db()
    with db.connect() as conn:
        conn.execute("DELETE FROM comments")
        conn.execute("DELETE FROM posts")
    return TestClient(app)


def sample(**over):
    data = {"title": "오늘 뭐 먹지", "author": "홍길동", "description": "점심 메뉴를\n골라 줍니다.",
            "github_url": "https://github.com/a/b", "deploy_url": "https://lunch.example.com",
            "demo_url": "https://youtu.be/dQw4w9WgXcQ", "password": "pw1234"}
    data.update(over)
    return data
