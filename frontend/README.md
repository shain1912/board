# 서비스 쇼케이스 웹 (React)

React 19 + Vite + React Router. 데이터는 전부 백엔드 REST API(`/api/v1`)에서 가져옵니다.

```bash
npm install
npm run dev      # http://127.0.0.1:5173, /api·/mcp·/llms.txt·/prompt.txt는 BACKEND_URL(기본 127.0.0.1:8000)로 프록시
npm run build    # tsc -b && vite build → dist/
```

배포는 저장소 루트 `vercel.json`의 `frontend` 서비스로 합니다. 모든 경로가 `index.html`로 가고(SPA), `/api/*`·`/mcp`·`/llms.txt`·`/prompt.txt`는 백엔드 서비스가 받습니다.

| 경로 | 화면 |
|---|---|
| `/` | 목록·검색·페이지, "코딩 에이전트에게 맡기기" 프롬프트 복사 |
| `/posts/new` | 등록 |
| `/posts/:id` | 상세(영상, 링크, 설명, 댓글, 삭제) |
| `/posts/:id/edit` | 비밀번호 확인 후 수정 |
