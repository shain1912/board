import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Errors from "../components/Errors";
import PostForm from "../components/PostForm";
import type { Post } from "../types";
import { useTitle } from "../util";
import NotFound from "./NotFound";

/** 비밀번호를 먼저 확인(/auth)한 뒤에 수정 폼을 보여 준다. */
export default function EditPost() {
  const id = Number(useParams().id);
  const navigate = useNavigate();
  const [post, setPost] = useState<Post | null>(null);
  const [missing, setMissing] = useState(false);
  const [password, setPassword] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  useTitle("프로젝트 수정");

  useEffect(() => {
    void api.get(id).then(setPost).catch((e) => e instanceof ApiError && e.status === 404 && setMissing(true));
  }, [id]);

  async function unlock(e: FormEvent) {
    e.preventDefault();
    try {
      await api.checkPassword(id, password);
      setUnlocked(true);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    }
  }

  if (missing) return <NotFound />;
  if (!post) return <div className="editor" aria-busy="true" />;

  return (
    <>
      <h1>프로젝트 수정</h1>
      <p className="muted">{post.title}</p>
      {!unlocked ? (
        <>
          <Errors messages={errors} />
          <form className="editor unlock" onSubmit={unlock}>
            <label className="pw">글 비밀번호
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoFocus
                placeholder="등록할 때 정한 비밀번호" autoComplete="current-password" />
            </label>
            <div className="actions">
              <Link className="btn ghost" to={`/posts/${id}`}>취소</Link>
              <button className="btn">확인</button>
            </div>
          </form>
        </>
      ) : (
        <PostForm initial={post} currentSlides={post.slides} submitLabel="수정 완료" cancelTo={`/posts/${id}`}
          askPassword={false}
          onSubmit={async (fields, _pw, slides) => {
            await api.update(id, fields, password);
            if (slides.kind === "file") await api.setSlides(id, password, { html: slides.html });
            else if (slides.kind === "link") await api.setSlides(id, password, { url: slides.url });
            else if (slides.kind === "none" && post.slides) await api.setSlides(id, password, {});
            navigate(`/posts/${id}`);
          }} />
      )}
    </>
  );
}
