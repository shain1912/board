import react from "@vitejs/plugin-react";
import { defineConfig, type ProxyOptions } from "vite";

// 개발 중에는 백엔드(uv run board-api, 8000번)로 API·MCP·안내 파일을 넘긴다.
// 배포에서는 vercel.json의 Services 라우팅이 같은 일을 한다.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(
      ["/api", "/mcp", "/llms.txt", "/prompt.txt"].map((p) => [
        p,
        {
          target: backend,
          // 백엔드가 안내문·글 주소에 프런트 주소(5173)를 쓰도록 원래 호스트를 넘긴다.
          configure: (proxy) =>
            proxy.on("proxyReq", (req, r) => {
              if (r.headers.host) req.setHeader("x-forwarded-host", r.headers.host);
            }),
        } satisfies ProxyOptions,
      ]),
    ),
  },
});
