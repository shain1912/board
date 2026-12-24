---
name: post
description: 지금 작업 중인(또는 사용자가 가리킨) 프로젝트를 프로젝트 게시판에 올린다. 발표자료(웹 슬라이드덱)도 만들어 함께 올릴 수 있다. "게시판에 올려줘", "프로젝트 올려줘", "이 프로젝트 소개 글 써줘", "발표자료 만들어서 올려줘" 같은 요청에 쓴다. board MCP 서버의 create_post 도구를 사용한다.
---

# 프로젝트 게시판에 올리기

게시판의 글 하나 = 프로젝트 하나. 발표회에서 이 글의 발표자료를 띄우고 한 사람당 5분씩 발표한다. 아래 6개 항목이 **모두 필수**이고, 서버가 하나라도 빠지거나 형식이 틀리면 거절한다.

| 항목 | 규칙 |
|---|---|
| `title` | 프로젝트 이름, 100자 이내 |
| `author` | 서비스를 만든 사람/팀 (Claude 아님), 50자 이내 |
| `description` | 설명, 일반 텍스트 (마크다운 렌더링 안 됨, 줄바꿈은 유지) |
| `github_url` | `https://github.com/<owner>/<repo>` |
| `deploy_url` | 배포된 서비스 주소, http(s) |
| `demo_url` | 데모 영상 주소, http(s). YouTube·Vimeo·https .mp4/.webm은 페이지에 바로 재생된다 |

**원칙: 모르는 값은 지어내지 않는다.** 저장소·README·배포 설정에서 확인되지 않은 값은 사용자에게 묻는다. 데모 영상 주소도 추측하지 않는다. 단, 영상이 없다고 "올릴 수 없다"며 멈추지 않는다. 아래 1-1 순서로 녹화를 직접 하거나 사용자가 할 수 있게 준비한다.

## 순서

### 1. 사실 모으기 (작업 폴더 기준)

- **GitHub 링크**: `git remote get-url origin` → `https://github.com/<owner>/<repo>` 형태로 정규화한다 (`.git` 제거, `git@github.com:a/b` → `https://github.com/a/b`).
  `gh repo view --json visibility,homepageUrl,description`로 공개 여부도 확인한다. **PRIVATE이면** 방문자가 코드를 볼 수 없다고 알리고 그대로 올릴지 묻는다.
- **배포 링크**: 순서대로 찾는다. `gh repo view`의 `homepageUrl` → README에 적힌 배포 주소 → `.vercel/project.json`이 있으면 `vercel project inspect` / `vercel ls --prod` → `package.json`의 `homepage`.
  찾았으면 `curl -sL -o /dev/null -w "%{http_code}" --max-time 15 <url>`로 열리는지 확인한다. HEAD(`-I`)는 쓰지 않는다. HEAD를 거절(405)하는 서버가 많아 멀쩡한 링크를 깨졌다고 오판한다. 2xx/3xx가 아니면 사용자에게 알린다.
- **데모 영상**: README에서 YouTube/Vimeo/영상 링크를 찾는다. 없으면 이미 찍어 둔 영상이 있는지 사용자에게 묻고, 없으면 1-1로 간다.

### 1-1. 데모 영상이 없을 때: 녹화하기

배포 링크가 열리는 것을 확인한 뒤, 두 방법을 제안하고 사용자가 고르게 한다.

- **Claude가 녹화**: 헤드리스 브라우저가 배포 링크를 30초쯤 둘러보며 녹화한다. 이미 깔린 Chrome·Edge를 쓰므로 브라우저를 따로 내려받지 않는다.
  ```bash
  uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" --with playwright showcase record <배포 링크> -o demo.webm
  ```
  주요 기능을 보여 줘야 하는 서비스(검색, 버튼, 입력 흐름)는 README와 라우트를 읽고 Playwright 스크립트를 직접 써서 녹화한다. 설정은 `browser.new_context(record_video_dir=..., record_video_size={"width":1280,"height":720})`이고, 끝나면 `context.close()`로 영상을 저장한다.
  녹화 뒤에는 `demo-frames/`의 장면 캡처를 Read로 열어 본다. 빈 화면, 오류 페이지, 로그인 화면만 찍혔으면 시나리오를 고쳐 다시 찍는다.
- **사용자가 조작하며 녹화**: 아래 명령을 사용자가 직접 실행하게 안내한다(`! ` 접두어로 이 세션에서 실행하면 된다). 브라우저 창이 열리면 사용자가 시연하고, 터미널에서 Enter를 누르면 저장된다.
  ```bash
  uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" --with playwright showcase record <배포 링크> --interactive -o demo.webm
  ```
  화면 전체(다른 앱 포함)를 찍고 싶다면 OS 녹화 기능을 알려 준다. Windows는 Win+Alt+R(Xbox Game Bar)이나 캡처 도구의 녹화, macOS는 Cmd+Shift+5.

로그인이 필요한 서비스는 테스트 계정으로 찍고, 실제 개인정보·비밀번호·API 키가 화면에 나오지 않게 한다.

영상을 올릴 곳은 사용자에게 묻는다. 어느 쪽이든 공개되므로 확인을 받은 뒤에만 올린다.
- 사용자가 YouTube에 '일부 공개'로 올리고 링크를 알려 준다. 목록에 썸네일이 나와 가장 보기 좋다.
- 사용자가 동의하면 서비스 저장소의 GitHub 릴리스에 올린다. 아래 명령은 `showcase-demo` 릴리스를 만들고 재생 주소를 출력하며, 그 주소를 `demo_url`로 쓴다.
  ```bash
  uvx --from "git+https://github.com/shain1912/board#subdirectory=cli" showcase upload-demo demo.webm -y
  ```
- **저자**: `gh api user --jq '.name // .login'` 또는 `git config user.name`을 후보로 두고 사용자에게 확인받는다.
- **서비스 이름**: README 제목, `package.json`/`pyproject.toml`의 name, 사이트 `<title>` 순서로 후보를 잡는다.

### 2. 설명 쓰기

README와 코드(라우트, 주요 화면, 의존성)를 읽고 한국어로 쓴다. 마크다운 기호(`#`, `**`)는 쓰지 않는다. 화면에 그대로 보이기 때문이다. 아래 틀을 따른다. 전체 300~1200자.

```
<한 문장 소개: 누구를 위해 무엇을 해 주는 서비스인지>

어떤 문제를 푸나요
<2~3문장>

주요 기능
- <기능 1>
- <기능 2>
- <기능 3>

기술 스택
<프레임워크, DB, 배포 환경 등을 쉼표로>

써 보는 방법
<배포 링크에서 처음 해 볼 일 1~2단계. 테스트 계정이 있으면 여기에>
```

코드에 없는 기능, 확인 안 된 사용자 수·성능 수치는 쓰지 않는다.

### 2-1. 발표자료 (함께 올린다)

발표회에서 이 글의 발표자료를 띄우고 5분 동안 발표하므로, 글을 올릴 때 발표자료도 함께 올린다. HTML 파일과 링크(URL) 둘 다 된다.

1. 저장소에서 찾는다: `slides.html`, `slides/index.html`, `docs/slides.html`, `presentation.html`, README의 Google Slides·Canva 링크.
2. 없으면 사용자에게 따로 만든 발표자료(링크나 파일)가 있는지 묻는다.
3. 그것도 없으면 아래 규칙으로 만든다.

- HTML 한 파일, 6~8장, 5분 분량: 제목·한 줄 소개 → 문제 → 해결(데모 화면) → 주요 기능 → 구조·기술 → 배운 점·다음 계획
- ←/→ 키와 클릭으로 넘어가게 하고, 16:9 화면을 꽉 채운다. 외부 스크립트는 CDN(reveal.js 등)을 써도 된다. 이미지는 외부 https 주소로 넣는다(3MB 제한).
- 내용은 README와 코드에서 확인된 사실만. 만든 파일을 사용자에게 보여 주고(브라우저로 열어 보게) 확인받는다.

게시한 뒤 `set_slides(post_id, file_path=...)` 또는 `set_slides(post_id, url=...)`로 올린다. 링크만 있으면 `create_post(..., slides_url=...)`로 함께 넣어도 된다.

### 3. 중복 확인

`list_posts(query=<프로젝트 이름>)`으로 같은 프로젝트가 이미 있는지 본다. 있으면 새 글 대신 `showcase:update` 스킬로 수정할지 묻는다.

### 4. 사용자 확인 후 게시

게시판은 공개 사이트다. 6개 항목과 발표자료를 아래처럼 보여 주고 **확인을 받은 뒤에만** `create_post`를 호출한다.

```
프로젝트 이름: ...
저자: ...
배포 링크: ...
GitHub: ...
데모 영상: ...
설명:
...
발표자료: slides.html (7장) / 링크 / 없음
```

### 5. 결과 알리기

응답의 `url`(글 주소)과 `password`를 사용자에게 준다. 비밀번호는 웹에서 글을 수정·삭제할 때 필요하다고 함께 알린다.
도구가 오류를 돌려주면 메시지를 그대로 전하고, 입력값 오류면 해당 항목만 고쳐서 다시 시도한다.

## 참고

- 글마다 비밀번호가 있다. `create_post`에 `password`를 안 주면 자동으로 만들고 이 컴퓨터에 저장해 두므로, 이후 `showcase:update`로 고칠 때는 따로 넘길 필요가 없다. 사용자가 원하는 비밀번호가 있으면 `password`로 넘긴다.
- MCP 도구가 보이지 않으면 `/mcp`에서 `plugin:showcase:board` 서버 연결 상태를 확인하라고 안내한다. 이 서버는 `uv`가 설치돼 있어야 실행된다 (https://docs.astral.sh/uv/).
