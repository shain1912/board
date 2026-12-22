import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, ApiError } from "../api";
import AgentPrompt from "../components/AgentPrompt";
import PostCard from "../components/PostCard";
import type { PostPage } from "../types";
import { useTitle } from "../util";

export default function Home() {
  useTitle();
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const page = Math.max(1, Number(params.get("page")) || 1);
  const [data, setData] = useState<PostPage | null>(null);
  const [error, setError] = useState("");
  const [input, setInput] = useState(q);

  useEffect(() => {
    let live = true;
    setError("");
    api.list(q, page).then((d) => live && setData(d))
      .catch((e) => live && setError(e instanceof ApiError ? e.message : String(e)));
    return () => { live = false; };
  }, [q, page]);
  useEffect(() => {
    setInput(q);
  }, [q]);

  function search(e: FormEvent) {
    e.preventDefault();
    setParams(input.trim() ? { q: input.trim() } : {});
  }

  return (
    <>
      <section className="hero">
        <h1>만든 프로젝트를 올리고 발표하세요</h1>
        <p className="muted">프로젝트마다 GitHub 저장소, 데모 영상, 배포 링크, 저자, 설명을 올리고 발표자료(웹 슬라이드덱)를 붙일 수 있습니다. 발표회에서 순서를 섞고 한 사람당 5분씩 진행합니다.</p>
      </section>

      {!q && page === 1 && <AgentPrompt />}

      <div className="toolbar">
        <span className="muted">{q && `"${q}" 검색 결과 `}{data ? `총 ${data.total}개` : ""}</span>
        <form className="search" role="search" onSubmit={search}>
          <input type="search" value={input} onChange={(e) => setInput(e.target.value)} placeholder="프로젝트 이름·설명·저자 검색" aria-label="검색어" />
          <button className="btn ghost">검색</button>
        </form>
      </div>

      {error ? (
        <div className="empty">{error}</div>
      ) : !data ? (
        <div className="grid" aria-busy="true">{[0, 1, 2].map((i) => <div key={i} className="card skeleton" />)}</div>
      ) : data.posts.length ? (
        <div className="grid">{data.posts.map((p) => <PostCard key={p.id} p={p} />)}</div>
      ) : (
        <div className="empty">
          {q ? "검색 결과가 없습니다." : <>아직 올라온 프로젝트가 없습니다. <Link to="/posts/new">첫 프로젝트를 올려 보세요.</Link></>}
        </div>
      )}

      {data && data.pages > 1 && (
        <nav className="pager" aria-label="페이지">
          {Array.from({ length: data.pages }, (_, i) => i + 1).map((n) => (
            <Link key={n} className={n === page ? "on" : ""} to={`/?${new URLSearchParams({ ...(q && { q }), page: String(n) })}`}>{n}</Link>
          ))}
        </nav>
      )}
    </>
  );
}
