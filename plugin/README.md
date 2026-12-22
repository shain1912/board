# showcase 플러그인

[프로젝트 게시판 게시판](https://board-psi-cyan.vercel.app)에 Claude Code에서 바로 서비스 소개 글을 올리고, 고치고, 둘러보는 플러그인입니다.

## 설치

필요한 것: [uv](https://docs.astral.sh/uv/getting-started/installation/) (MCP 서버 실행용)

```
/plugin marketplace add shain1912/board
/plugin install showcase@showcase
```

업데이트: `/plugin marketplace update showcase`

## 구성

| 구성 요소 | 설명 |
|---|---|
| `skills/post` → `showcase:post` | 저장소·README·배포 정보로 6개 항목을 채우고, 사용자 확인 후 게시 |
| `skills/update` → `showcase:update` | 글 수정, 링크 점검, 삭제 |
| `skills/browse` → `showcase:browse` | 목록 요약·검색·비교, 피드백 댓글 |
| `mcp/` → MCP 서버 `board` | Python(uv) 서버. 게시판 JSON API를 호출 |

### MCP 도구

| 도구 | 설명 |
|---|---|
| `list_posts(query, page)` | 서비스 목록·검색 (12개씩) |
| `get_post(post_id)` | 소개 글 + 댓글, 이 PC에 비밀번호가 저장돼 있는지 |
| `create_post(title, author, description, github_url, deploy_url, demo_url, password?)` | 등록. 비밀번호를 안 주면 자동 생성 |
| `update_post(post_id, ..., password?)` | 일부 항목 수정 |
| `delete_post(post_id, password?)` | 삭제 |
| `add_comment(post_id, content, author)` | 댓글 |

### 사용자 설정

`/plugin` → showcase → Configure에서 바꿉니다.

| 키 | 기본값 | 설명 |
|---|---|---|
| `board_url` | https://board-psi-cyan.vercel.app | 직접 띄운 게시판을 쓸 때만 변경 |
| `comment_author` | Claude | 댓글 기본 작성자 |
| `admin_token` | (비움) | 관리자 전용, 모든 글 수정·삭제. 자격 증명 저장소에 보관 |

### 데이터

글 비밀번호는 `~/.claude/plugins/data/showcase-showcase/post-passwords.json`에, MCP 서버의 가상환경은 같은 폴더의 `venv/`에 둡니다. 플러그인을 업데이트해도 유지되고, 삭제하면 함께 지워집니다.

## 개발

```bash
claude plugin validate ./plugin     # 매니페스트 검증
cd plugin/mcp && BOARD_URL=http://127.0.0.1:8000 uv run board-mcp   # MCP 서버 단독 실행 (stdio)
```

변경 후에는 `.claude-plugin/plugin.json`의 `version`을 올리고 [CHANGELOG](../CHANGELOG.md)에 적습니다.
