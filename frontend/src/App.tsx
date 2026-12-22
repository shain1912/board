import { useEffect } from "react";
import { Link, Route, Routes, useLocation } from "react-router-dom";
import EditPost from "./pages/EditPost";
import Home from "./pages/Home";
import NewPost from "./pages/NewPost";
import NotFound from "./pages/NotFound";
import PostDetail from "./pages/PostDetail";
import Present from "./pages/Present";
import PresentStage from "./pages/PresentStage";

export default function App() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);

  return (
    <>
      <header className="top">
        <div className="wrap">
          <Link className="brand" to="/">프로젝트 게시판</Link>
          <nav className="nav">
            <Link className="btn ghost" to="/present">발표회</Link>
            <Link className="btn" to="/posts/new">프로젝트 올리기</Link>
          </nav>
        </div>
      </header>
      <main className="wrap">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/posts/new" element={<NewPost />} />
          <Route path="/posts/:id" element={<PostDetail />} />
          <Route path="/posts/:id/edit" element={<EditPost />} />
          <Route path="/present" element={<Present />} />
          <Route path="/present/:id" element={<PresentStage />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <footer className="wrap foot muted">
        <a href="/llms.txt">llms.txt</a> · <a href="/api/docs">API 문서</a> · 원격 MCP <code>/mcp</code> ·{" "}
        <a href="https://github.com/shain1912/board" target="_blank" rel="noreferrer">GitHub</a>
      </footer>
    </>
  );
}
