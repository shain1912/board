# showcase CLI

[서비스 쇼케이스 게시판](https://board-psi-cyan.vercel.app)을 터미널에서 쓰는 CLI입니다.
게시판 웹과 Claude Code 플러그인(MCP 도구·스킬)으로 하던 일을 같은 규칙으로 할 수 있습니다.

## 설치

필요한 것: [uv](https://docs.astral.sh/uv/getting-started/installation/)

```bash
uv tool install "git+https://github.com/shain1912/board#subdirectory=cli"
showcase --help
```

설치 없이 한 번만 쓰기:

```bash
uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" showcase list
```

업데이트는 `uv tool upgrade showcase-cli`, 삭제는 `uv tool uninstall showcase-cli`입니다.

## 명령

| 명령 | 하는 일 | 웹·플러그인에서 대응하는 것 |
|---|---|---|
| `showcase list [-q 검색어] [-p 페이지] [--mine]` | 서비스 목록·검색. `--mine`은 이 컴퓨터에서 올린 글만 | 목록 화면, `list_posts`, `showcase:browse` |
| `showcase show <번호>` | 소개 글 전체와 댓글 | 상세 화면, `get_post` |
| `showcase post [--from-repo [경로]] [항목 옵션]` | 서비스 소개 글 올리기 | 등록 폼, `create_post`, `showcase:post` |
| `showcase slides <번호> [파일\|링크] [--remove]` | 발표자료(웹 슬라이드덱 .html 또는 링크) 올리기·바꾸기·지우기. 인자가 없으면 지금 발표자료를 보여 줌 | 등록·수정 폼의 발표자료, `set_slides` |
| `showcase edit <번호> [항목 옵션]` | 일부 항목만 수정 | 수정 화면, `update_post`, `showcase:update` |
| `showcase delete <번호>` | 삭제(확인 후) | 삭제 팝업, `delete_post` |
| `showcase comment <번호> "내용"` | 댓글 | 댓글 폼, `add_comment` |
| `showcase check [번호...] [--all]` | 배포·GitHub·데모 영상 링크가 열리는지 점검. 깨진 링크가 있으면 종료 코드 1 | `showcase:update`의 링크 점검 |
| `showcase record <주소> [--interactive] [-o demo.webm]` | 배포된 서비스를 녹화해 데모 영상 만들기 | 데모 영상이 없을 때 |
| `showcase upload-demo <파일>` | 영상을 서비스 저장소의 GitHub 릴리스에 올리고 재생 주소 받기 | 데모 영상 주소 |
| `showcase open [번호]` | 브라우저로 열기 | |
| `showcase config [set\|unset <키> <값>]` | 설정 보기·바꾸기 | 플러그인 Configure |

모든 명령에 `--json`(결과를 JSON으로)과 `--url`(다른 게시판 주소)을 붙일 수 있습니다.

항목 옵션: `--title`, `--author`, `--github`, `--deploy`, `--demo`, `--description` 또는 `--description-file <파일|->`, `--slides <파일|링크>`(edit에서 `""`이면 지움), `--password`

## 서비스 올리기

```bash
cd 내-프로젝트
showcase post --from-repo
```

`--from-repo`는 `showcase:post` 스킬과 같은 순서로, 확인되는 값만 채웁니다.

| 항목 | 어디서 찾나 |
|---|---|
| GitHub | `git remote get-url origin` (SSH 주소도 https로 바꿈) |
| 배포 링크 | `gh repo view`의 homepageUrl → README의 vercel.app·netlify.app·github.io 등 주소 |
| 데모 영상 | README의 YouTube·Vimeo·.mp4 링크 |
| 저자 | `gh api user` → `git config user.name` |
| 서비스 이름 | README 첫 `# 제목` → 폴더 이름 |
| 설명 | README 제목 아래 소개 부분을 초안으로 |
| 발표자료 | `slides.html`, `slides/index.html`, `docs/slides.html`, `presentation.html` 파일 → README의 Google Slides·Canva 링크 |

찾지 못한 항목은 터미널에서 물어봅니다. 옵션으로 준 값이 항상 우선합니다. 게시 전에:
- 같은 이름이나 같은 GitHub 주소의 글이 있는지 확인합니다.
- 링크가 열리는지 GET으로 점검합니다.
- 미리보기를 보여 주고 확인을 받습니다.

스크립트에서 쓸 때는 모든 항목을 옵션으로 주고 `-y`를 붙입니다.

```bash
showcase post -y \
  --title "날씨 한눈에" --author "홍길동" \
  --github https://github.com/me/weather --deploy https://weather.vercel.app \
  --demo https://youtu.be/xxxxxxxxxxx --description-file intro.txt \
  --slides slides.html
```

발표회에서 이 글의 발표자료를 띄우고 5분씩 발표하므로 발표자료도 함께 올리세요. `--slides`에는 웹 슬라이드덱 HTML 파일(3MB 이내)이나 Google Slides·Canva 같은 링크를 줍니다. 발표자료 없이 올리면 안내가 나오고, 나중에 `showcase slides <번호> slides.html`로 따로 올릴 수 있습니다.

## 데모 영상이 없을 때

영상이 없다고 멈출 필요는 없습니다. 배포된 서비스를 녹화해서 바로 만들 수 있습니다. 녹화에는 playwright가 필요해서 `--with playwright`를 붙입니다. 이미 깔린 Chrome이나 Edge를 쓰므로 브라우저를 따로 내려받지 않습니다.

```bash
# 자동: 헤드리스 브라우저가 첫 화면, 스크롤, 주요 페이지를 30초 동안 둘러보며 녹화
uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" --with playwright \
  showcase record https://내-서비스.vercel.app -o demo.webm

# 직접 시연: 브라우저 창이 열리면 조작하고, 끝나면 터미널에서 Enter
uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" --with playwright \
  showcase record https://내-서비스.vercel.app --interactive -o demo.webm
```

녹화가 끝나면 `demo.webm`과 장면 캡처 폴더 `demo-frames/`가 생깁니다. 캡처를 보고 빈 화면이나 오류가 찍히지 않았는지 확인하세요.

영상은 다음 중 한 곳에 올립니다.
- YouTube에 '일부 공개'로 올리기. 목록에 썸네일이 나옵니다.
- `showcase upload-demo demo.webm`: 현재 저장소에 `showcase-demo` GitHub 릴리스를 만들어 올리고, 재생 주소를 알려 줍니다. `gh` 로그인이 필요하고, 영상은 공개됩니다. .webm·.mp4 주소는 게시판에서 바로 재생되고, 목록 카드에는 첫 장면이 나옵니다.

## 비밀번호

글마다 비밀번호가 있고 수정·삭제할 때 필요합니다. `post`에서 `--password`를 주지 않으면 자동으로 만들어 알려 주고 `~/.showcase-board/post-passwords.json`에 저장합니다. 이후 `edit`·`delete`는 저장된 비밀번호를 알아서 씁니다.

Claude Code 플러그인이 저장한 비밀번호(`~/.claude/plugins/data/showcase-showcase/post-passwords.json`)도 읽습니다. 그래서 Claude가 올린 글도 CLI로 고칠 수 있습니다. 웹에서 올린 글은 `--password`로 비밀번호를 주세요.

## 설정

| 무엇 | 방법 | 기본값 |
|---|---|---|
| 게시판 주소 | `showcase config set url <주소>` 또는 환경변수 `SHOWCASE_URL` | https://board-psi-cyan.vercel.app |
| 댓글 기본 작성자 | `showcase config set author <이름>` 또는 `SHOWCASE_AUTHOR` | git user.name → 익명 |
| 관리자 토큰 | 환경변수 `BOARD_API_TOKEN` (파일에 저장하지 않음) | 없음 |
| 데이터 폴더 | 환경변수 `SHOWCASE_DATA_DIR` | `~/.showcase-board` |

## 개발

```bash
cd cli
uv run showcase --help
SHOWCASE_URL=http://127.0.0.1:8000 uv run showcase list   # 로컬 백엔드(backend/)에 붙이기
```
