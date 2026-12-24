"""프로젝트 게시판 CLI.

게시판 웹·Claude Code 플러그인(MCP 도구와 스킬)으로 하던 일을 터미널에서 한다.
글 비밀번호는 플러그인과 같은 방식으로 이 컴퓨터에 저장해 두고 수정·삭제에 다시 쓴다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import unicodedata
import webbrowser
from pathlib import Path
from typing import Any

import httpx

__version__ = "0.3.0"

DEFAULT_URL = "https://board-psi-cyan.vercel.app"
DATA_DIR = Path(os.environ.get("SHOWCASE_DATA_DIR") or Path.home() / ".showcase-board")
CONFIG_FILE = DATA_DIR / "config.json"
PASSWORDS_FILE = DATA_DIR / "post-passwords.json"
# Claude Code 플러그인이 저장한 비밀번호도 읽는다(쓰지는 않음). Claude가 올린 글을 CLI로 고칠 수 있게.
PLUGIN_PASSWORDS = Path.home() / ".claude" / "plugins" / "data" / "showcase-showcase" / "post-passwords.json"

FIELDS = {  # API 키: (화면 이름, CLI 옵션)
    "title": ("서비스 이름", "--title"),
    "author": ("저자", "--author"),
    "deploy_url": ("배포 링크", "--deploy"),
    "github_url": ("GitHub", "--github"),
    "demo_url": ("데모 영상", "--demo"),
    "description": ("설명", "--description"),
}
SLIDES_FILES = ("slides.html", "slides/index.html", "docs/slides.html", "presentation.html", "deck.html", "docs/presentation.html")
SLIDES_LINK = r"docs\.google\.com/presentation|canva\.com/design|pitch\.com|slides\.com|gamma\.app"
SLIDES_MAX_BYTES = 3_000_000
CONFIG_KEYS = {"url": "게시판 주소", "author": "댓글 기본 작성자"}


class CliError(Exception):
    pass


# ---------- 설정 ----------

def load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_config(cfg: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


class Ctx:
    def __init__(self, args: argparse.Namespace):
        cfg = load_config()
        self.url = (args.url or os.environ.get("SHOWCASE_URL") or os.environ.get("BOARD_URL")
                    or cfg.get("url") or DEFAULT_URL).rstrip("/")
        self.author = os.environ.get("SHOWCASE_AUTHOR") or cfg.get("author") or ""
        self.token = os.environ.get("BOARD_API_TOKEN") or ""
        self.json = getattr(args, "json", False)

    # ---------- 비밀번호 저장소 ----------

    def _key(self, post_id: int) -> str:
        return f"{self.url}#{post_id}"

    @staticmethod
    def _read(path: Path) -> dict[str, str]:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def saved_password(self, post_id: int) -> str | None:
        key = self._key(post_id)
        return self._read(PASSWORDS_FILE).get(key) or self._read(PLUGIN_PASSWORDS).get(key)

    def save_password(self, post_id: int, password: str | None) -> None:
        data = self._read(PASSWORDS_FILE)
        if password is None:
            if data.pop(self._key(post_id), None) is None:
                return
        else:
            data[self._key(post_id)] = password
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        PASSWORDS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            PASSWORDS_FILE.chmod(0o600)
        except OSError:
            pass

    def my_post_ids(self) -> list[int]:
        prefix = f"{self.url}#"
        keys = {**self._read(PLUGIN_PASSWORDS), **self._read(PASSWORDS_FILE)}
        return sorted((int(k[len(prefix):]) for k in keys if k.startswith(prefix)), reverse=True)

    # ---------- HTTP ----------

    def request(self, method: str, path: str, headers: dict | None = None, **kw: Any) -> Any:
        headers = {"User-Agent": f"showcase-cli/{__version__}", **(headers or {})}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            r = httpx.request(method, f"{self.url}{path}", headers=headers, timeout=20, **kw)
        except httpx.HTTPError as e:
            raise CliError(f"게시판 서버({self.url})에 연결할 수 없습니다: {e}") from e
        if r.status_code == 403:
            raise CliError("이 글의 비밀번호가 없거나 틀렸습니다. --password로 비밀번호를 주세요.")
        if r.status_code == 404:
            raise CliError("해당 글을 찾을 수 없습니다.")
        if r.status_code == 422:
            detail = r.json().get("detail")
            if isinstance(detail, list) and all(isinstance(d, str) for d in detail):
                raise CliError("입력값을 확인하세요:\n  - " + "\n  - ".join(detail))
            raise CliError(f"입력값 오류: {detail}")
        if r.is_error:
            raise CliError(f"게시판 서버 오류 {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else None

    def post_url(self, post_id: int) -> str:
        return f"{self.url}/posts/{post_id}"


# ---------- 출력 도우미 ----------

def josa(word: str, pair: str) -> str:
    """josa("배포 링크", "은는") → "배포 링크는". 받침이 있으면 앞 글자, 없으면 뒤 글자."""
    c = word.rstrip()[-1:]
    has_final = "가" <= c <= "힣" and (ord(c) - 0xAC00) % 28 != 0
    if pair == "으로로":
        return word + ("으로" if has_final and (ord(c) - 0xAC00) % 28 != 8 else "로")
    return word + (pair[0] if has_final else pair[1])


def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def fit(s: str, n: int) -> str:
    s = " ".join(str(s).split())
    if width(s) > n:
        out = ""
        for c in s:
            if width(out + c) > n - 1:
                break
            out += c
        s = out + "…"
    return s + " " * (n - width(s))


def table(rows: list[list[str]], widths: list[int]) -> str:
    return "\n".join("  ".join(fit(c, w) for c, w in zip(r, widths)).rstrip() for r in rows)


def emit_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def confirm(question: str, yes: bool) -> bool:
    if yes:
        return True
    if not interactive():
        raise CliError(f"{question} → 확인할 수 없는 환경입니다. -y로 확인을 건너뛰세요.")
    return input(f"{question} [y/N] ").strip().lower() in ("y", "yes", "ㅛ")


def ask(label: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    return input(f"{label}{hint}: ").strip() or default


def ask_multiline(label: str, default: str = "") -> str:
    print(f"{label} (여러 줄 입력, 끝내려면 '.'만 있는 줄 입력{', 그냥 .이면 아래 초안 사용' if default else ''})")
    if default:
        print("  ┌ 초안\n" + "\n".join("  │ " + line for line in default.splitlines()) + "\n  └")
    lines: list[str] = []
    while (line := input()) != ".":
        lines.append(line)
    return "\n".join(lines).strip() or default


def read_text_arg(value: str | None, file: str | None) -> str | None:
    if file:
        return sys.stdin.read() if file == "-" else Path(file).read_text(encoding="utf-8")
    return value


# ---------- 입력 검증 (서버와 같은 규칙, 미리 알려 주기용) ----------

def local_errors(fields: dict) -> list[str]:
    errors = []
    for key, (label, opt) in FIELDS.items():
        if key in fields and not str(fields[key]).strip():
            errors.append(f"{label}({opt}) 항목이 비어 있습니다.")
    for key in ("github_url", "deploy_url", "demo_url"):
        v = fields.get(key)
        if v and not re.match(r"^https?://[^\s/]+", v):
            errors.append(f"{josa(FIELDS[key][0], '은는')} http(s)://로 시작하는 주소여야 합니다: {v}")
    gh = fields.get("github_url")
    if gh and re.match(r"^https?://", gh) and not re.match(r"^https?://(www\.)?github\.com/", gh):
        errors.append(f"GitHub 링크는 github.com 주소여야 합니다: {gh}")
    return errors


def check_link(client: httpx.Client, url: str) -> tuple[bool, str]:
    """GET으로 확인한다(HEAD를 거절하는 서버가 있다). 본문은 받지 않는다."""
    try:
        with client.stream("GET", url) as r:
            ok = r.status_code < 400
            return ok, str(r.status_code)
    except httpx.TimeoutException:
        return False, "시간 초과"
    except httpx.ConnectError:
        return False, "연결 실패"
    except httpx.HTTPError as e:
        return False, type(e).__name__


def link_client() -> httpx.Client:
    return httpx.Client(follow_redirects=True, timeout=15,
                        headers={"User-Agent": f"Mozilla/5.0 (showcase-cli/{__version__})"})


# ---------- 저장소에서 정보 모으기 (showcase:post 스킬과 같은 순서) ----------

def run(cmd: list[str], cwd: Path) -> str:
    if not shutil.which(cmd[0]):
        return ""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.strip() if p.returncode == 0 else ""


def normalize_github(remote: str) -> str:
    remote = remote.strip()
    m = re.match(r"^(?:git@github\.com:|ssh://git@github\.com/|https?://(?:[^@/]+@)?github\.com/)([^/]+)/(.+?)(?:\.git)?/?$", remote)
    return f"https://github.com/{m.group(1)}/{m.group(2)}" if m else ""


DEPLOY_HOSTS = r"vercel\.app|netlify\.app|pages\.dev|github\.io|onrender\.com|fly\.dev|railway\.app|web\.app|firebaseapp\.com|herokuapp\.com|streamlit\.app|hf\.space|surge\.sh|deno\.dev"
VIDEO = r"youtube\.com/watch\?v=[\w-]+|youtu\.be/[\w-]+|youtube\.com/shorts/[\w-]+|vimeo\.com/\d+|\S+\.(?:mp4|webm)\b"
URL_RE = re.compile(r"https?://[^\s)\]>\"'`]+")


def readme_of(path: Path) -> str:
    for name in ("README.md", "readme.md", "README.MD", "README", "README.rst"):
        if (path / name).is_file():
            return (path / name).read_text(encoding="utf-8", errors="replace")
    return ""


def readme_intro(text: str) -> str:
    """README 제목 다음부터 첫 ## 전까지를 일반 텍스트 초안으로."""
    lines, started = [], False
    for line in text.splitlines():
        if line.startswith("# ") and not started:
            started = True
            continue
        if line.startswith("## "):
            break
        if line.lstrip().startswith(("```", "<", "[![", "![")):
            continue
        lines.append(line)
    out = "\n".join(lines)
    out = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", out)       # [텍스트](링크) → 텍스트
    out = re.sub(r"(\*\*|__|`)", "", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def gather_repo(path: Path) -> tuple[dict, list[str]]:
    """저장소에서 확인되는 값만 채운다. 모르는 값은 비워 두고 notes에 이유를 남긴다."""
    found: dict[str, str] = {}
    notes: list[str] = []
    if not run(["git", "rev-parse", "--is-inside-work-tree"], path):
        raise CliError(f"git 저장소가 아닙니다: {path}")
    root = Path(run(["git", "rev-parse", "--show-toplevel"], path) or path)

    remote = run(["git", "remote", "get-url", "origin"], root)
    if gh := normalize_github(remote):
        found["github_url"] = gh
    else:
        notes.append(f"origin이 GitHub 주소가 아닙니다({remote or '없음'}).")

    repo = {}
    if found.get("github_url"):
        raw = run(["gh", "repo", "view", found["github_url"], "--json", "visibility,homepageUrl,description"], root)
        repo = json.loads(raw) if raw else {}
        if repo.get("visibility") == "PRIVATE":
            notes.append("저장소가 PRIVATE입니다. 방문자는 코드를 볼 수 없습니다.")
        elif not raw:
            notes.append("gh로 저장소 정보를 못 읽었습니다(gh 미설치·미로그인). 배포 링크는 README에서 찾습니다.")

    readme = readme_of(root)
    urls = URL_RE.findall(readme)
    if repo.get("homepageUrl"):
        found["deploy_url"] = repo["homepageUrl"]
    elif deploy := next((u for u in urls if re.search(rf"://[^/]*({DEPLOY_HOSTS})", u)), None):
        found["deploy_url"] = deploy.rstrip(".,")
    if video := next((u for u in urls if re.search(VIDEO, u)), None):
        found["demo_url"] = video.rstrip(".,")
    else:
        notes.append("README에 데모 영상 링크가 없습니다.")

    if m := re.search(r"^# (.+)$", readme, re.M):
        found["title"] = m.group(1).strip()
    else:
        found["title"] = root.name

    author = run(["gh", "api", "user", "--jq", ".name // .login"], root) or run(["git", "config", "user.name"], root)
    if author:
        found["author"] = author

    for name in SLIDES_FILES:
        if (root / name).is_file():
            found["slides"] = str(root / name)
            break
    else:
        if link := next((u for u in urls if re.search(SLIDES_LINK, u)), None):
            found["slides"] = link.rstrip(".,")
        else:
            notes.append("발표자료(slides.html 또는 Google Slides 등 링크)가 없습니다.")

    if intro := readme_intro(readme):
        found["description"] = intro
    elif repo.get("description"):
        found["description"] = repo["description"]
    return found, notes


# ---------- 명령 ----------

def cmd_list(ctx: Ctx, a: argparse.Namespace) -> None:
    if a.mine:
        ids = ctx.my_post_ids()
        posts = []
        for i in ids:
            try:
                posts.append(ctx.request("GET", f"/api/v1/posts/{i}"))
            except CliError:
                pass  # 이미 지워진 글
        data = {"total": len(posts), "page": 1, "posts": posts}
    else:
        data = ctx.request("GET", "/api/v1/posts", params={"q": a.query, "page": a.page, "per_page": a.per_page})
    if ctx.json:
        return emit_json(data)
    posts = data["posts"]
    if not posts:
        print("글이 없습니다." if not a.query else f"'{a.query}' 검색 결과가 없습니다.")
        return
    rows = [["번호", "서비스 이름", "저자", "등록일", "댓글"]]
    for p in posts:
        n = p.get("comment_count", len(p.get("comments", [])))
        rows.append([f"#{p['id']}", p["title"], p["author"], p["created_at"][:10], str(n)])
    print(table(rows, [6, 40, 16, 10, 4]))
    if not a.mine:
        pages = max(1, -(-data["total"] // a.per_page))
        print(f"\n총 {data['total']}개 · {data['page']}/{pages} 페이지")


def cmd_show(ctx: Ctx, a: argparse.Namespace) -> None:
    p = ctx.request("GET", f"/api/v1/posts/{a.id}")
    p["url"] = ctx.post_url(a.id)
    p["password_saved_locally"] = ctx.saved_password(a.id) is not None
    if ctx.json:
        return emit_json(p)
    edited = f" (수정 {p['updated_at']})" if p.get("updated_at") not in (None, p["created_at"]) else ""
    print(f"#{p['id']} {p['title']}\n{p['author']} · {p['created_at']}{edited} · 조회 {p.get('views', 0)}\n")
    for key in ("deploy_url", "github_url", "demo_url"):
        print(f"  {fit(FIELDS[key][0], 10)}{p[key]}")
    print(f"  {fit('글 주소', 10)}{p['url']}\n")
    print(p["description"])
    comments = p.get("comments", [])
    print(f"\n댓글 {len(comments)}개")
    for c in comments:
        print(f"  - {c['author']} ({c['created_at'][:16]}): {c['content']}")
    if p["password_saved_locally"]:
        print("\n이 컴퓨터에 이 글의 비밀번호가 저장되어 있어 edit/delete에 자동으로 씁니다.")


def collect_fields(a: argparse.Namespace) -> dict:
    return {k: v for k, v in {
        "title": a.title, "author": a.author, "github_url": a.github, "deploy_url": a.deploy,
        "demo_url": a.demo, "description": read_text_arg(a.description, a.description_file),
        "slides": a.slides,
    }.items() if v is not None}


def is_url(v: str) -> bool:
    return bool(re.match(r"^https?://", v or ""))


def slides_body(value: str) -> dict:
    """--slides 값(파일 경로 또는 링크) → PUT /slides 본문. 빈 문자열이면 지우기."""
    if not value:
        return {"html": None, "url": None}
    if is_url(value):
        return {"url": value}
    path = Path(value)
    if not path.is_file():
        raise CliError(f"발표자료 파일이 없습니다: {value}")
    if path.suffix.lower() not in (".html", ".htm"):
        raise CliError(f"발표자료 파일은 HTML 웹 슬라이드덱(.html)이어야 합니다: {value}")
    if path.stat().st_size > SLIDES_MAX_BYTES:
        raise CliError("발표자료 파일이 3MB를 넘습니다. 이미지는 외부 https 주소로 넣어 주세요.")
    return {"html": path.read_text(encoding="utf-8")}


def slides_label(value: str | None) -> str:
    if not value:
        return "(없음)"
    return f"링크 {value}" if is_url(value) else f"파일 {value}"


SLIDES_HINT = ("! 발표자료도 함께 올리세요. 발표회에서 이 글의 발표자료를 띄우고 5분씩 발표합니다.\n"
               "    --slides slides.html                 (웹 슬라이드덱 HTML 한 파일, 3MB 이내)\n"
               "    --slides https://docs.google.com/... (Google Slides·Canva 등 링크)\n"
               "  없으면 README를 바탕으로 6~8장짜리 HTML 슬라이드를 만들어 쓰세요(코딩 에이전트에 맡겨도 됩니다).")


def preview(fields: dict) -> str:
    out = [f"{FIELDS[k][0]}: {fields.get(k, '(없음)')}" for k in ("title", "author", "deploy_url", "github_url", "demo_url")]
    return ("\n".join(out) + "\n설명:\n" + "\n".join("  " + line for line in fields.get("description", "(없음)").splitlines())
            + f"\n발표자료: {slides_label(fields.get('slides'))}")


def cmd_post(ctx: Ctx, a: argparse.Namespace) -> None:
    fields: dict[str, str] = {}
    notes: list[str] = []
    if a.from_repo is not None:
        fields, notes = gather_repo(Path(a.from_repo).resolve())
        for n in notes:
            print(f"! {n}", file=sys.stderr)
    fields.update(collect_fields(a))

    missing = [k for k in FIELDS if not fields.get(k)]
    if "demo_url" in missing:
        target = fields.get("deploy_url") or "<배포 링크>"
        print("! 데모 영상이 없으면 먼저 녹화하세요:\n"
              f"    showcase record {target} -o demo.webm               (자동 둘러보기)\n"
              f"    showcase record {target} --interactive -o demo.webm (직접 시연)\n"
              "  그다음 YouTube '일부 공개' 링크를 쓰거나 showcase upload-demo demo.webm 으로 주소를 받으세요.",
              file=sys.stderr)
    if not fields.get("slides"):
        print(SLIDES_HINT, file=sys.stderr)
    if missing and interactive() and not a.yes:
        print("빈 항목을 채워 주세요(모르는 값은 지어내지 말고 확인해서 넣으세요).")
        for k in missing:
            fields[k] = ask_multiline(FIELDS[k][0]) if k == "description" else ask(FIELDS[k][0])
        missing = [k for k in FIELDS if not fields.get(k)]
    elif fields.get("description") and a.from_repo is not None and "description" not in collect_fields(a) and interactive() and not a.yes:
        fields["description"] = ask_multiline("설명 (README 소개를 초안으로 넣었습니다)", fields["description"])
    if missing:
        raise CliError("필수 항목이 비었습니다: " + ", ".join(f"{FIELDS[k][0]}({FIELDS[k][1]})" for k in missing))
    if errors := local_errors(fields):
        raise CliError("입력값을 확인하세요:\n  - " + "\n  - ".join(errors))
    slides_value = fields.pop("slides", None)
    slides = slides_body(slides_value) if slides_value else None

    # 중복 확인
    dupes = [p for p in ctx.request("GET", "/api/v1/posts", params={"q": fields["title"], "per_page": 100})["posts"]
             if p["title"] == fields["title"] or p["github_url"].rstrip("/") == fields["github_url"].rstrip("/")]
    if dupes and not a.allow_duplicate:
        listed = ", ".join(f"#{p['id']} {p['title']}" for p in dupes)
        if not interactive() or a.yes:
            raise CliError(f"같은 서비스로 보이는 글이 이미 있습니다: {listed}\n"
                           f"수정하려면 showcase edit <번호>, 그래도 새로 올리려면 --allow-duplicate")
        if not confirm(f"같은 서비스로 보이는 글이 이미 있습니다: {listed}. 그래도 새로 올릴까요?", False):
            raise CliError("취소했습니다.")

    # 링크 점검
    if not a.no_check:
        with link_client() as client:
            for key in ("deploy_url", "github_url", "demo_url"):
                ok, code = check_link(client, fields[key])
                if not ok:
                    print(f"! {josa(FIELDS[key][0], '이가')} 열리지 않습니다({code}): {fields[key]}", file=sys.stderr)

    if not ctx.json:
        print("\n" + preview({**fields, "slides": slides_value}) + "\n")
    if not confirm(f"{ctx.url}에 공개로 게시할까요?", a.yes):
        raise CliError("취소했습니다.")

    password = a.password or secrets.token_urlsafe(9)
    post = ctx.request("POST", "/api/v1/posts", json={**fields, "password": password})
    ctx.save_password(post["id"], password)
    slides_error = None
    if slides:
        try:
            post = ctx.request("PUT", f"/api/v1/posts/{post['id']}/slides", json={**slides, "password": password})
        except CliError as e:
            slides_error = str(e)
    post["url"] = ctx.post_url(post["id"])
    post["password"] = password
    if ctx.json:
        return emit_json(post)
    print(f"게시했습니다: {post['url']}")
    if post.get("slides"):
        print(f"발표자료: {post['slides']['url']}")
    if slides_error:
        print(f"! 글은 올렸지만 발표자료를 못 올렸습니다: {slides_error}\n  showcase slides {post['id']} <파일|링크> 로 다시 올리세요.", file=sys.stderr)
    print(f"비밀번호: {password}  (웹에서 수정·삭제할 때 필요합니다. 이 컴퓨터에도 저장해 뒀습니다.)")


def cmd_edit(ctx: Ctx, a: argparse.Namespace) -> None:
    body = collect_fields(a)
    slides = body.pop("slides", None)
    if slides is not None and not body:
        a.target, a.remove = slides, False
        return cmd_slides(ctx, a)
    if not body:
        raise CliError("수정할 항목을 하나 이상 주세요. 예) showcase edit 3 --deploy https://...")
    if errors := local_errors(body):
        raise CliError("입력값을 확인하세요:\n  - " + "\n  - ".join(errors))
    pw = a.password or ctx.saved_password(a.id)
    if pw:
        body["password"] = pw
    post = ctx.request("PATCH", f"/api/v1/posts/{a.id}", json=body)
    if slides is not None:
        post = ctx.request("PUT", f"/api/v1/posts/{a.id}/slides", json={**slides_body(slides), "password": pw})
    if a.password:
        ctx.save_password(a.id, a.password)
    if ctx.json:
        return emit_json({**post, "url": ctx.post_url(a.id)})
    print(f"수정했습니다: {ctx.post_url(a.id)}  ({', '.join(FIELDS[k][0] for k in body if k in FIELDS)})")


def cmd_slides(ctx: Ctx, a: argparse.Namespace) -> None:
    if a.remove:
        value = ""
    elif a.target is not None:
        value = a.target
    else:
        p = ctx.request("GET", f"/api/v1/posts/{a.id}")
        if ctx.json:
            return emit_json(p.get("slides"))
        print(f"발표자료: {p['slides']['url']}" if p.get("slides") else
              f"#{a.id}에는 발표자료가 없습니다. showcase slides {a.id} slides.html 로 올리세요.")
        return
    pw = a.password or ctx.saved_password(a.id)
    post = ctx.request("PUT", f"/api/v1/posts/{a.id}/slides", json={**slides_body(value), "password": pw})
    if a.password:
        ctx.save_password(a.id, a.password)
    if ctx.json:
        return emit_json(post.get("slides"))
    print(f"발표자료를 지웠습니다: {ctx.post_url(a.id)}" if not value else
          f"발표자료를 올렸습니다: {post['slides']['url']}")


def cmd_delete(ctx: Ctx, a: argparse.Namespace) -> None:
    post = ctx.request("GET", f"/api/v1/posts/{a.id}")
    if not confirm(f"#{a.id} '{post['title']}' 글을 삭제할까요? 댓글도 함께 지워지고 되돌릴 수 없습니다.", a.yes):
        raise CliError("취소했습니다.")
    pw = a.password or ctx.saved_password(a.id)
    ctx.request("DELETE", f"/api/v1/posts/{a.id}", headers={"X-Post-Password": pw} if pw else None)
    ctx.save_password(a.id, None)
    if ctx.json:
        return emit_json({"deleted": a.id})
    print(f"#{a.id} 글을 삭제했습니다.")


def cmd_comment(ctx: Ctx, a: argparse.Namespace) -> None:
    content = sys.stdin.read() if a.text == "-" else a.text
    author = a.author or ctx.author or run(["git", "config", "user.name"], Path.cwd()) or "익명"
    post = ctx.request("POST", f"/api/v1/posts/{a.id}/comments", json={"content": content, "author": author})
    if ctx.json:
        return emit_json(post["comments"][-1])
    print(f"댓글을 달았습니다({author}): {ctx.post_url(a.id)}")


def cmd_check(ctx: Ctx, a: argparse.Namespace) -> None:
    if a.ids:
        posts = [ctx.request("GET", f"/api/v1/posts/{i}") for i in a.ids]
    elif a.all:
        posts, page = [], 1
        while True:
            data = ctx.request("GET", "/api/v1/posts", params={"page": page, "per_page": 100})
            posts += data["posts"]
            if len(posts) >= data["total"] or not data["posts"]:
                break
            page += 1
    else:
        posts = []
        for i in ctx.my_post_ids():
            try:
                posts.append(ctx.request("GET", f"/api/v1/posts/{i}"))
            except CliError:
                pass
        if not posts:
            raise CliError("이 컴퓨터에서 올린 글이 없습니다. 글 번호를 주거나 --all을 쓰세요.")

    if not posts:
        return emit_json([]) if ctx.json else print("점검할 글이 없습니다.")
    results, broken = [], 0
    with link_client() as client:
        for p in posts:
            row = {"id": p["id"], "title": p["title"]}
            for key in ("deploy_url", "github_url", "demo_url"):
                ok, code = check_link(client, p[key])
                row[key] = {"url": p[key], "ok": ok, "status": code}
                broken += not ok
            results.append(row)
    if ctx.json:
        emit_json(results)
    else:
        rows = [["번호", "서비스 이름", "배포", "GitHub", "데모 영상"]]
        for r in results:
            rows.append([f"#{r['id']}", r["title"], *[("✓ " if r[k]["ok"] else "✗ ") + r[k]["status"]
                                                      for k in ("deploy_url", "github_url", "demo_url")]])
        print(table(rows, [6, 30, 10, 10, 10]))
        print(f"\n{len(results)}개 글, 깨진 링크 {broken}개" + ("" if not broken else " → showcase edit <번호> --deploy ... 로 고치세요"))
    if broken:
        raise SystemExit(1)


def cmd_open(ctx: Ctx, a: argparse.Namespace) -> None:
    url = ctx.post_url(a.id) if a.id else ctx.url
    webbrowser.open(url)
    print(url)


def cmd_config(ctx: Ctx, a: argparse.Namespace) -> None:
    cfg = load_config()
    if a.action == "set":
        if a.key not in CONFIG_KEYS or a.value is None:
            raise CliError(f"사용법: showcase config set <{'|'.join(CONFIG_KEYS)}> <값>")
        cfg[a.key] = a.value.rstrip("/") if a.key == "url" else a.value
        save_config(cfg)
        print(f"{josa(CONFIG_KEYS[a.key], '을를')} 저장했습니다: {cfg[a.key]}")
        return
    if a.action == "unset":
        cfg.pop(a.key or "", None)
        save_config(cfg)
        print(f"{a.key} 설정을 지웠습니다.")
        return
    info = {
        "url": ctx.url, "author": ctx.author or "(git user.name 또는 익명)",
        "admin_token": "설정됨 (BOARD_API_TOKEN)" if ctx.token else "없음",
        "config_file": str(CONFIG_FILE), "password_store": str(PASSWORDS_FILE),
        "plugin_password_store": str(PLUGIN_PASSWORDS) + ("" if PLUGIN_PASSWORDS.exists() else " (없음)"),
        "my_posts": ctx.my_post_ids(),
    }
    if ctx.json:
        return emit_json(info)
    for k, v in info.items():
        print(f"{fit(k, 22)}{v}")


# ---------- 데모 영상: 녹화와 올리기 ----------

RECORD_HINT = ('녹화에는 playwright가 필요합니다. 이렇게 실행하세요:\n'
               '  uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" --with playwright showcase record <주소>\n'
               '또는 설치해 둔 CLI에 추가: uv tool install --with playwright "git+https://github.com/shain1912/board#subdirectory=cli"')


def launch_browser(p, headless: bool):
    """이미 깔린 Chrome·Edge를 먼저 쓰고(내려받기 없음), 없으면 Playwright Chromium."""
    errors = []
    for channel in ("chrome", "msedge", None):
        try:
            return p.chromium.launch(channel=channel, headless=headless) if channel else p.chromium.launch(headless=headless)
        except Exception as e:  # noqa: BLE001 - 다음 브라우저로
            errors.append(f"{channel or 'chromium'}: {str(e).splitlines()[0]}")
    raise CliError("브라우저를 열 수 없습니다. Chrome이나 Edge를 설치하거나 'uvx playwright install chromium'을 실행하세요.\n  "
                   + "\n  ".join(errors))


def auto_tour(page, url: str, seconds: float, shot) -> None:
    """첫 화면 → 천천히 스크롤 → 같은 사이트의 주요 페이지 몇 개 → 첫 화면."""
    from urllib.parse import urljoin, urlparse
    import time

    deadline = time.monotonic() + seconds
    origin = urlparse(url).netloc

    def scroll_through(share: float) -> None:
        end = time.monotonic() + share
        height = page.evaluate("document.documentElement.scrollHeight - innerHeight")
        steps = max(1, int(share / 0.35))
        for i in range(1, steps + 1):
            if time.monotonic() > min(end, deadline):
                break
            page.evaluate(f"window.scrollTo({{top: {height} * {i} / {steps}, behavior: 'smooth'}})")
            page.wait_for_timeout(350)
        page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
        page.wait_for_timeout(600)

    page.wait_for_timeout(1800)
    shot("첫 화면")
    scroll_through(seconds * 0.25)
    skip = re.compile(r"log ?out|sign ?out|로그아웃|delete|삭제|remove|탈퇴|/api/|\.(zip|pdf|png|jpe?g|gif|svg|webp|txt|json|xml|csv|md|mp4|webm)(\?|$)", re.I)
    hrefs = page.eval_on_selector_all("a[href]", "els => els.map(a => [a.getAttribute('href'), a.textContent.trim()])")
    seen, targets = {urlparse(url).path or "/"}, []
    for href, text in hrefs:
        full = urljoin(page.url, href or "")
        u = urlparse(full)
        if u.netloc != origin or u.scheme not in ("http", "https") or skip.search(u.path) or skip.search(text):
            continue
        if (u.path or "/") not in seen:
            seen.add(u.path or "/")
            targets.append(full.split("#")[0])
    # 콘텐츠 페이지를 먼저, 입력 폼(등록·로그인·가입)은 나중에
    form_like = re.compile(r"new|create|edit|sign ?(in|up)|log ?in|register|등록|가입|로그인|작성", re.I)
    targets.sort(key=lambda t: bool(form_like.search(t)))
    for target in targets[:3]:
        if time.monotonic() > deadline - 4:
            break
        try:
            page.goto(target, wait_until="load", timeout=15000)
        except Exception:  # noqa: BLE001 - 열리지 않는 페이지는 건너뜀
            continue
        page.wait_for_timeout(1500)
        shot(urlparse(target).path)
        scroll_through(min(3.5, max(1, deadline - time.monotonic() - 3)))
    if page.url.rstrip("/") != url.rstrip("/"):
        page.goto(url, wait_until="load")
    page.wait_for_timeout(max(800, int((deadline - time.monotonic()) * 1000)))


def cmd_record(ctx: Ctx, a: argparse.Namespace) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise CliError(RECORD_HINT) from None
    import tempfile

    if not re.match(r"^https?://", a.target):
        raise CliError("녹화할 주소는 http(s)://로 시작해야 합니다.")
    out = Path(a.output).resolve()
    if out.suffix.lower() != ".webm":
        raise CliError("녹화 파일은 .webm으로 저장합니다(게시판에서 바로 재생됩니다). 예) -o demo.webm")
    frames = out.with_name(out.stem + "-frames")
    frames.mkdir(parents=True, exist_ok=True)
    for old in frames.glob("*.png"):
        old.unlink()
    size = {"width": a.width, "height": a.height}
    headless = not a.interactive or bool(os.environ.get("SHOWCASE_RECORD_HEADLESS"))

    with sync_playwright() as p, tempfile.TemporaryDirectory() as tmp:
        browser = launch_browser(p, headless=headless)
        context = browser.new_context(viewport=size, record_video_dir=tmp, record_video_size=size, locale="ko-KR")
        page = context.new_page()
        count = 0

        def shot(label: str) -> None:
            nonlocal count
            count += 1
            name = re.sub(r"[^\w가-힣-]+", "-", label).strip("-") or "page"
            page.screenshot(path=frames / f"{count:02d}-{name}.png")

        try:
            page.goto(a.target, wait_until="load", timeout=30000)
        except Exception as e:  # noqa: BLE001
            context.close(); browser.close()
            raise CliError(f"주소를 열 수 없습니다: {a.target} ({str(e).splitlines()[0]})") from None
        if a.interactive:
            print("녹화 중입니다. 브라우저 창에서 서비스를 시연하세요.\n다 되면 여기서 Enter를 누르세요(창을 닫지 마세요).",
                  file=sys.stderr)
            shot("시작")
            try:
                input()
            except EOFError:
                pass
            try:
                shot("끝")
            except Exception:  # noqa: BLE001 - 사용자가 창을 닫은 경우
                pass
        else:
            print(f"{a.target} 을(를) {a.seconds:g}초 동안 둘러보며 녹화합니다…", file=sys.stderr)
            auto_tour(page, a.target, a.seconds, shot)
            shot("마지막")
        video = page.video
        try:
            context.close()
        except Exception:  # noqa: BLE001
            pass
        src = Path(video.path()) if video else None
        browser.close()
        if not src or not src.exists() or src.stat().st_size == 0:
            raise CliError("영상이 저장되지 않았습니다. 다시 시도하세요.")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), out)

    info = {"video": str(out), "size_mb": round(out.stat().st_size / 1e6, 2), "frames": str(frames),
            "frame_count": len(list(frames.glob("*.png")))}
    if ctx.json:
        return emit_json(info)
    print(f"녹화했습니다: {out} ({info['size_mb']} MB)")
    print(f"장면 캡처 {info['frame_count']}장: {frames}  ← 빈 화면이나 오류가 찍히지 않았는지 확인하세요")
    print("다음: YouTube에 '일부 공개'로 올려 링크를 쓰거나, showcase upload-demo " + out.name + " 로 GitHub 릴리스에 올리세요.")


def cmd_upload_demo(ctx: Ctx, a: argparse.Namespace) -> None:
    from urllib.parse import quote

    file = Path(a.file)
    if not file.is_file():
        raise CliError(f"파일이 없습니다: {file}")
    if file.suffix.lower() not in (".mp4", ".webm"):
        raise CliError("게시판에서 바로 재생되도록 .mp4나 .webm 파일만 올립니다.")
    if not shutil.which("gh"):
        raise CliError("GitHub CLI(gh)가 필요합니다: https://cli.github.com 설치 후 gh auth login")
    if a.repo:
        repo = a.repo.removeprefix("https://github.com/").strip("/")
    else:
        gh_url = normalize_github(run(["git", "remote", "get-url", "origin"], Path.cwd()))
        if not gh_url:
            raise CliError("현재 폴더의 GitHub 저장소를 찾지 못했습니다. --repo owner/name 으로 알려 주세요.")
        repo = gh_url.removeprefix("https://github.com/")
    asset = re.sub(r"\s+", ".", file.name)
    url = f"https://github.com/{repo}/releases/download/{quote(a.tag)}/{quote(asset)}"
    mb = file.stat().st_size / 1e6
    if not confirm(f"{file.name}({mb:.1f} MB)을 {repo} 저장소의 GitHub 릴리스 '{a.tag}'에 올릴까요? 누구나 볼 수 있게 공개됩니다.", a.yes):
        raise CliError("취소했습니다.")

    def gh(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["gh", *args, "-R", repo], capture_output=True, text=True, encoding="utf-8")

    if gh("release", "view", a.tag).returncode == 0:
        r = gh("release", "upload", a.tag, f"{file}#{asset}", "--clobber")
    else:
        r = gh("release", "create", a.tag, f"{file}#{asset}", "--title", "Demo video",
               "--notes", "프로젝트 게시판 데모 영상 (showcase upload-demo)")
    if r.returncode != 0:
        raise CliError(f"gh 실패: {(r.stderr or r.stdout).strip()[:500]}")
    with link_client() as client:
        ok, code = check_link(client, url)
    if ctx.json:
        return emit_json({"url": url, "reachable": ok, "status": code})
    print(f"올렸습니다: {url}" + ("" if ok else f"  (아직 열리지 않습니다: {code})"))
    print("이 주소를 데모 영상으로 쓰세요. 예) showcase post --from-repo --demo " + url)


# ---------- 인자 ----------

def add_field_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--title", help="서비스 이름 (100자 이내)")
    p.add_argument("--author", help="서비스를 만든 사람/팀 (50자 이내)")
    p.add_argument("--github", help="https://github.com/<owner>/<repo>")
    p.add_argument("--deploy", help="배포된 서비스 주소")
    p.add_argument("--demo", help="데모 영상 주소 (YouTube·Vimeo·.mp4는 페이지에서 바로 재생)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--description", help="설명 (일반 텍스트, 줄바꿈 유지)")
    g.add_argument("--description-file", metavar="FILE", help="설명을 파일에서 읽기 ('-'면 표준 입력)")
    p.add_argument("--slides", metavar="FILE|URL",
                   help="발표자료: 웹 슬라이드덱 .html 파일(3MB 이내) 또는 Google Slides 등 링크. edit에서 \"\"이면 지움")
    p.add_argument("--password", help="글 비밀번호 (post에서 생략하면 자동 생성)")


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--url", help=f"게시판 주소 (기본 {DEFAULT_URL}, 환경변수 SHOWCASE_URL)")
    common.add_argument("--json", action="store_true", help="결과를 JSON으로 출력")

    parser = argparse.ArgumentParser(
        prog="showcase",
        description="프로젝트 게시판 CLI. 글 하나 = 프로젝트 하나이며 프로젝트 이름·저자·설명·GitHub·배포 링크·데모 영상이 필수이고, 발표회에 쓸 발표자료(웹 슬라이드덱)도 함께 올립니다.",
        epilog="예) showcase post --from-repo --slides slides.html   (지금 저장소 정보 + 발표자료로 올리기)\n"
               "    showcase slides 3 https://docs.google.com/presentation/d/...   (발표자료만 올리기)\n"
               "    showcase record https://내-서비스.vercel.app   (데모 영상 녹화)\n"
               "    showcase list -q 날씨\n    showcase check --all\n\n"
               "관리자 토큰은 환경변수 BOARD_API_TOKEN으로 줍니다.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-V", "--version", action="version", version=f"showcase-cli {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="<명령>")

    p = sub.add_parser("list", parents=[common], help="프로젝트 목록·검색", aliases=["ls"])
    p.add_argument("-q", "--query", default="", help="서비스 이름·설명·저자 검색어")
    p.add_argument("-p", "--page", type=int, default=1)
    p.add_argument("-n", "--per-page", type=int, default=12)
    p.add_argument("--mine", action="store_true", help="이 컴퓨터에서 올린 글만(비밀번호가 저장된 글)")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", parents=[common], help="소개 글 하나와 댓글 보기")
    p.add_argument("id", type=int)
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("post", parents=[common], help="프로젝트 글 올리기(발표자료 포함)",
                       description="빈 항목은 물어봅니다. --from-repo는 git 원격·gh·README에서 확인되는 값만 채웁니다.")
    add_field_options(p)
    p.add_argument("--from-repo", nargs="?", const=".", metavar="PATH",
                   help="저장소에서 GitHub·배포 링크·데모 영상·발표자료(slides.html 등)·저자·이름·설명 초안을 채움 (기본: 현재 폴더)")
    p.add_argument("-y", "--yes", action="store_true", help="확인 없이 게시")
    p.add_argument("--allow-duplicate", action="store_true", help="같은 서비스 글이 있어도 새로 올림")
    p.add_argument("--no-check", action="store_true", help="게시 전 링크 점검 건너뛰기")
    p.set_defaults(func=cmd_post)

    p = sub.add_parser("edit", parents=[common], help="소개 글 일부 항목 수정")
    p.add_argument("id", type=int)
    add_field_options(p)
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("slides", parents=[common], help="발표자료(웹 슬라이드덱 .html 또는 링크) 올리기·보기·지우기",
                       description="예) showcase slides 3 slides.html / showcase slides 3 https://docs.google.com/presentation/... / showcase slides 3 --remove")
    p.add_argument("id", type=int)
    p.add_argument("target", nargs="?", metavar="FILE|URL", help="생략하면 지금 발표자료를 보여 줌")
    p.add_argument("--remove", action="store_true", help="발표자료 지우기")
    p.add_argument("--password", help="글 비밀번호 (이 컴퓨터에서 올린 글이면 생략)")
    p.set_defaults(func=cmd_slides)

    p = sub.add_parser("delete", parents=[common], help="소개 글 삭제", aliases=["rm"])
    p.add_argument("id", type=int)
    p.add_argument("--password", help="글 비밀번호 (이 컴퓨터에서 올린 글이면 생략)")
    p.add_argument("-y", "--yes", action="store_true", help="확인 없이 삭제")
    p.set_defaults(func=cmd_delete)

    p = sub.add_parser("comment", parents=[common], help="댓글 달기")
    p.add_argument("id", type=int)
    p.add_argument("text", help="댓글 내용 ('-'면 표준 입력)")
    p.add_argument("--author", help="작성자 (기본: config author → git user.name → 익명)")
    p.set_defaults(func=cmd_comment)

    p = sub.add_parser("check", parents=[common], help="배포·GitHub·데모 영상 링크가 열리는지 점검")
    p.add_argument("ids", nargs="*", type=int, help="글 번호 (생략하면 이 컴퓨터에서 올린 글)")
    p.add_argument("--all", action="store_true", help="게시판의 모든 글")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("record", parents=[common], help="배포된 서비스를 녹화해 데모 영상(.webm) 만들기",
                       description="기본은 헤드리스 브라우저가 자동으로 둘러보며 녹화합니다. --interactive는 창을 띄워 직접 시연합니다. "
                                   "playwright가 필요합니다(uvx ... --with playwright showcase record).")
    p.add_argument("target", metavar="URL", help="녹화할 주소 (보통 배포 링크)")
    p.add_argument("-o", "--output", default="demo.webm", help="저장할 파일 (기본 demo.webm, 장면 캡처는 demo-frames/)")
    p.add_argument("--interactive", action="store_true", help="브라우저 창을 띄워 직접 시연하고 Enter로 끝내기")
    p.add_argument("--seconds", type=float, default=30, help="자동 둘러보기 길이 (기본 30초)")
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.set_defaults(func=cmd_record)

    p = sub.add_parser("upload-demo", parents=[common], help="영상 파일을 GitHub 릴리스에 올리고 재생 주소 받기")
    p.add_argument("file", help=".webm 또는 .mp4 파일")
    p.add_argument("--repo", help="owner/name (기본: 현재 폴더의 origin)")
    p.add_argument("--tag", default="showcase-demo", help="릴리스 태그 (기본 showcase-demo)")
    p.add_argument("-y", "--yes", action="store_true", help="확인 없이 올리기")
    p.set_defaults(func=cmd_upload_demo)

    p = sub.add_parser("open", parents=[common], help="브라우저로 열기")
    p.add_argument("id", type=int, nargs="?")
    p.set_defaults(func=cmd_open)

    p = sub.add_parser("config", parents=[common], help="설정 보기·바꾸기")
    p.add_argument("action", nargs="?", choices=["show", "set", "unset"], default="show")
    p.add_argument("key", nargs="?", choices=list(CONFIG_KEYS))
    p.add_argument("value", nargs="?")
    p.set_defaults(func=cmd_config)
    return parser


def main(argv: list[str] | None = None) -> None:
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        args.func(Ctx(args), args)
    except CliError as e:
        print(f"오류: {e}", file=sys.stderr)
        raise SystemExit(1) from None
    except (KeyboardInterrupt, EOFError):
        print("\n취소했습니다.", file=sys.stderr)
        raise SystemExit(130) from None
