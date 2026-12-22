# 서비스 쇼케이스

직접 만든 웹 서비스를 소개하는 게시판과, Claude Code에서 바로 글을 올리는 플러그인입니다.
글 하나가 서비스 하나이며 아래 항목이 **모두 필수**입니다.

서비스 이름 · 저자 · 설명 · GitHub 링크 · 배포 링크 · 데모 영상

게시판: https://board-psi-cyan.vercel.app

쓰는 방법은 네 가지이며 규칙은 모두 같습니다.

| 방법 | 대상 | 시작하기 |
|---|---|---|
| 웹 | 사람 | [서비스 등록](https://board-psi-cyan.vercel.app/posts/new) |
| Claude Code 플러그인 | Claude (스킬 + MCP) | [아래](#claude-code-플러그인-설치) · [plugin/](plugin/README.md) |
| CLI | 터미널·스크립트 | `uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"` · [cli/](cli/README.md) |
| JSON API | 다른 프로그램 | [아래](#json-api) |

LLM·에이전트용 안내는 [/llms.txt](https://board-psi-cyan.vercel.app/llms.txt)에 있습니다. 항목 규칙, API, 도구, 최근 소개된 서비스 목록을 담고 있습니다.

## Claude Code 플러그인 설치

필요한 것: [uv](https://docs.astral.sh/uv/getting-started/installation/) (MCP 서버 실행용)

```
/plugin marketplace add shain1912/board
/plugin install showcase@showcase
```

Claude Code 2.1.275 이상이면 한 줄로도 됩니다.

```
/plugin install showcase --marketplace shain1912/board
```

설치하면 스킬 3개와 MCP 서버(`plugin:showcase:board`)가 함께 켜집니다.

| 스킬 | 이런 말에 반응 |
|---|---|
| `showcase:post` | "이 프로젝트 쇼케이스에 올려줘": 저장소·README·배포 정보로 6개 항목을 채우고, 확인을 받은 뒤 게시 |
| `showcase:update` | "배포 주소 바뀌었어", "링크 깨졌는지 봐줘": 글 수정·링크 점검·삭제 |
| `showcase:browse` | "요즘 올라온 서비스 정리해줘", "피드백 남겨줘": 목록 요약·검색·비교·댓글 |

| MCP 도구 | 설명 |
|---|---|
| `list_posts(query, page)` | 서비스 목록·검색 (12개씩) |
| `get_post(post_id)` | 소개 글 + 댓글 |
| `create_post(title, author, description, github_url, deploy_url, demo_url, password?)` | 서비스 등록 |
| `update_post(post_id, ..., password?)` | 일부 항목 수정 |
| `delete_post(post_id, password?)` | 삭제 |
| `add_comment(post_id, content, author)` | 댓글 |

### 비밀번호

글마다 비밀번호가 있고, 수정·삭제할 때 필요합니다. 플러그인으로 글을 올리면 비밀번호를 자동으로 만들어
이 컴퓨터(`~/.claude/plugins/data/...`)에 저장해 두고, 이후 수정·삭제에 알아서 씁니다. 웹에서 고칠 때를 위해 비밀번호는 게시 직후 한 번 알려 줍니다.

### 설정 (`/plugin` → showcase → Configure)

| 항목 | 기본값 | 설명 |
|---|---|---|
| 게시판 주소 | https://board-psi-cyan.vercel.app | 직접 띄운 게시판을 쓸 때만 변경 |
| 댓글 작성자 이름 | Claude | |
| 관리자 토큰 | (비움) | 관리자 전용. 모든 글을 수정·삭제 가능 |

## CLI

```bash
uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"

showcase list -q 날씨              # 목록·검색
showcase post --from-repo         # 지금 저장소 정보로 채워서 올리기 (확인 후 게시)
showcase edit 3 --deploy https://새-주소.vercel.app
showcase check --all              # 링크 점검
```

플러그인이 저장한 글 비밀번호도 읽기 때문에 Claude가 올린 글을 CLI로 고칠 수 있습니다. 자세한 내용은 [cli/README.md](cli/README.md)를 보세요.

## 저장소 구조

```
.claude-plugin/marketplace.json   플러그인 마켓플레이스
plugin/                           Claude Code 플러그인 (showcase)
  .claude-plugin/plugin.json      매니페스트: 스킬 + MCP 서버 + 사용자 설정
  skills/{post,update,browse}/    스킬
  mcp/                            MCP 서버 (Python, uv)
cli/                              CLI (showcase 명령, Python, uv)
web/                              게시판 (FastAPI + Jinja2, Vercel 배포)
  src/board_web/llms.txt          /llms.txt 원본
docs/test-report/                 실배포 테스트 보고서와 스크린샷
CHANGELOG.md                      변경 기록
```

## 게시판 개발·배포

```bash
cd web
uv run board-web          # http://127.0.0.1:8000, web/board.db (SQLite)
```

- 배포: Vercel (root directory `web`) + Neon Postgres. `master`에 push하면 자동 배포됩니다.
- 환경변수: `DATABASE_URL` (있으면 Postgres), `BOARD_API_TOKEN` (관리자 토큰), `BOARD_DB`, `BOARD_PORT`, `BOARD_RELOAD=1`

### JSON API

읽기는 공개입니다. 쓰기는 웹 폼과 같은 규칙으로, 글마다 비밀번호를 쓰고 관리자 토큰(`Authorization: Bearer`)이 있으면 비밀번호 없이 됩니다.

| 메서드 | 경로 | 권한 |
|---|---|---|
| GET | `/api/posts?q=&page=&per_page=`, `/api/posts/{id}` | - |
| POST | `/api/posts` `{title, author, description, github_url, deploy_url, demo_url, password}` | password 4자 이상 |
| PATCH | `/api/posts/{id}` `{...수정할 항목, password}` | 글 비밀번호 또는 관리자 |
| DELETE | `/api/posts/{id}` (헤더 `X-Post-Password`) | 글 비밀번호 또는 관리자 |
| POST | `/api/posts/{id}/comments` `{content, author}` | - |
| GET | `/llms.txt` | - (LLM·에이전트용 안내) |

## 테스트

2026-12-22 실배포 환경에서 플러그인·스킬·MCP 도구·웹 화면·보안 규칙 45개 항목을 확인했습니다. [테스트 보고서](docs/test-report/README.md)
