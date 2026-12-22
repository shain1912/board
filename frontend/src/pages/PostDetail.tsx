import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Errors from "../components/Errors";
import SlidesViewer from "../components/SlidesViewer";
import VideoPlayer from "../components/VideoPlayer";
import type { Post } from "../types";
import { dt, host, useTitle } from "../util";
import NotFound from "./NotFound";

export default function PostDetail() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const [post, setPost] = useState<Post | null>(null);
  const [missing, setMissing] = useState(false);
  useTitle(post?.title);

  // StrictMode에서 두 번 불려도 조회수는 한 번만 올린다.
  const tracked = useRef(0);
  useEffect(() => {
    const track = tracked.current !== id;
    tracked.current = id;
    void api.get(id, track).then(setPost).catch((e) => e instanceof ApiError && e.status === 404 && setMissing(true));
  }, [id]);

  if (missing || !Number.isInteger(id)) return <NotFound />;
  if (!post) return <article className="post skeleton-post" aria-busy="true" />;

  return (
    <>
      <article className="post">
        <h1>{post.title}</h1>
        <div className="meta muted">
          <span>저자 <strong className="ink">{post.author}</strong></span>
          <span>{dt(post.created_at)}</span>
          {post.updated_at !== post.created_at && <span>(수정 {dt(post.updated_at)})</span>}
          <span>조회 {post.views}</span>
        </div>
        <VideoPlayer post={post} />
        <dl className="links">
          {([["배포 링크", post.deploy_url], ["GitHub", post.github_url], ["데모 영상", post.demo_url]] as const).map(([label, url]) => (
            <div key={label}><dt>{label}</dt><dd><a href={url} target="_blank" rel="noopener noreferrer">{host(url)} ↗</a></dd></div>
          ))}
        </dl>
        {post.slides && (
          <>
            <h2 className="section">발표자료</h2>
            <SlidesViewer slides={post.slides} title={post.title} />
          </>
        )}
        <h2 className="section">설명</h2>
        <div className="body">{post.description}</div>
        <div className="actions">
          <Link className="btn ghost" to="/">목록</Link>
          <Link className="btn ghost" to={`/posts/${post.id}/edit`}>수정</Link>
          <DeleteButton id={post.id} onDeleted={() => navigate("/", { replace: true })} />
        </div>
      </article>
      <Comments post={post} onChange={setPost} />
    </>
  );
}

function DeleteButton({ id, onDeleted }: { id: number; onDeleted: () => void }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!confirm("이 프로젝트 글을 삭제할까요? 댓글도 함께 지워지고 되돌릴 수 없습니다.")) return;
    try {
      await api.remove(id, password);
      onDeleted();
    } catch (err) {
      setError(err instanceof ApiError ? err.messages[0] : String(err));
    }
  }

  return (
    <div className="delete">
      <button className="btn danger" type="button" aria-expanded={open} onClick={() => setOpen(!open)}>삭제</button>
      {open && (
        <form onSubmit={submit}>
          {error && <p className="delete-error" role="alert">{error}</p>}
          <div className="delete-row">
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required placeholder="비밀번호" autoFocus />
            <button className="btn danger">삭제 확인</button>
          </div>
        </form>
      )}
    </div>
  );
}

function Comments({ post, onChange }: { post: Post; onChange: (p: Post) => void }) {
  const [author, setAuthor] = useState("");
  const [content, setContent] = useState("");
  const [website, setWebsite] = useState("");
  const [errors, setErrors] = useState<string[]>([]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      onChange(await api.comment(post.id, content, author, website));
      setContent("");
      setErrors([]);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    }
  }

  return (
    <section id="comments" className="comments">
      <h2>댓글 {post.comments.length}</h2>
      {post.comments.map((c) => (
        <div className="comment" key={c.id}>
          <div className="meta"><strong>{c.author}</strong> <span className="muted">{dt(c.created_at)}</span></div>
          <div className="body">{c.content}</div>
        </div>
      ))}
      <form className="comment-form" onSubmit={submit}>
        <Errors messages={errors} />
        <input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="이름 (비우면 익명)" maxLength={30} aria-label="이름" />
        <input className="hp" value={website} onChange={(e) => setWebsite(e.target.value)} tabIndex={-1} autoComplete="off" aria-hidden="true" />
        <textarea value={content} onChange={(e) => setContent(e.target.value)} rows={3} maxLength={2000} required
          placeholder="써 본 소감이나 피드백을 남겨 주세요" aria-label="댓글 내용" />
        <button className="btn">댓글 등록</button>
      </form>
    </section>
  );
}
