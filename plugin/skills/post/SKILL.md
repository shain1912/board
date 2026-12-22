---
name: post
description: 지금 작업 중인(또는 사용자가 가리킨) 웹 서비스를 서비스 쇼케이스 게시판에 소개 글로 올린다. "게시판에 올려줘", "쇼케이스에 등록", "이 프로젝트 소개 글 써줘", "서비스 소개 올려줘" 같은 요청에 쓴다. board MCP 서버의 create_post 도구를 사용한다.
---

# 서비스 쇼케이스에 소개 글 올리기

게시판의 글 하나 = 웹 서비스 하나. 아래 6개 항목이 **모두 필수**이고, 서버가 하나라도 빠지거나 형식이 틀리면 거절한다.

| 항목 | 규칙 |
|---|---|
| `title` | 서비스 이름, 100자 이내 |
| `author` | 서비스를 만든 사람/팀 (Claude 아님), 50자 이내 |
| `description` | 설명, 일반 텍스트 (마크다운 렌더링 안 됨, 줄바꿈은 유지) |
| `github_url` | `https://github.com/<owner>/<repo>` |
| `deploy_url` | 배포된 서비스 주소, http(s) |
| `demo_url` | 데모 영상 주소, http(s). YouTube·Vimeo·.mp4는 페이지에 바로 재생된다 |

**원칙: 모르는 값은 지어내지 않는다.** 저장소·README·배포 설정에서 확인되지 않은 값은 사용자에게 묻는다. 특히 데모 영상 주소는 추측하지 않는다.

## 순서

### 1. 사실 모으기 (작업 폴더 기준)

- **GitHub 링크**: `git remote get-url origin` → `https://github.com/<owner>/<repo>` 형태로 정규화한다 (`.git` 제거, `git@github.com:a/b` → `https://github.com/a/b`).
  `gh repo view --json visibility,homepageUrl,description`로 공개 여부도 확인한다. **PRIVATE이면** 방문자가 코드를 볼 수 없다고 알리고 그대로 올릴지 묻는다.
- **배포 링크**: 순서대로 찾는다. `gh repo view`의 `homepageUrl` → README에 적힌 배포 주소 → `.vercel/project.json`이 있으면 `vercel project inspect` / `vercel ls --prod` → `package.json`의 `homepage`.
  찾았으면 `curl -sL -o /dev/null -w "%{http_code}" --max-time 15 <url>`로 열리는지 확인한다. HEAD(`-I`)는 쓰지 않는다. HEAD를 거절(405)하는 서버가 많아 멀쩡한 링크를 깨졌다고 오판한다. 2xx/3xx가 아니면 사용자에게 알린다.
- **데모 영상**: README에서 YouTube/Vimeo/영상 링크를 찾는다. 없으면 사용자에게 묻는다.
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

### 3. 중복 확인

`list_posts(query=<서비스 이름>)`으로 같은 서비스가 이미 있는지 본다. 있으면 새 글 대신 `showcase:update` 스킬로 수정할지 묻는다.

### 4. 사용자 확인 후 게시

게시판은 공개 사이트다. 6개 항목을 아래처럼 보여 주고 **확인을 받은 뒤에만** `create_post`를 호출한다.

```
서비스 이름: ...
저자: ...
배포 링크: ...
GitHub: ...
데모 영상: ...
설명:
...
```

### 5. 결과 알리기

응답의 `url`(글 주소)과 `password`를 사용자에게 준다. 비밀번호는 웹에서 글을 수정·삭제할 때 필요하다고 함께 알린다.
도구가 오류를 돌려주면 메시지를 그대로 전하고, 입력값 오류면 해당 항목만 고쳐서 다시 시도한다.

## 참고

- 글마다 비밀번호가 있다. `create_post`에 `password`를 안 주면 자동으로 만들고 이 컴퓨터에 저장해 두므로, 이후 `showcase:update`로 고칠 때는 따로 넘길 필요가 없다. 사용자가 원하는 비밀번호가 있으면 `password`로 넘긴다.
- MCP 도구가 보이지 않으면 `/mcp`에서 `plugin:showcase:board` 서버 연결 상태를 확인하라고 안내한다. 이 서버는 `uv`가 설치돼 있어야 실행된다 (https://docs.astral.sh/uv/).
