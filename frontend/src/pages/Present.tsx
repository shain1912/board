import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import Errors from "../components/Errors";
import { hostPassword } from "../presenter";
import type { Presentation, PostSummary } from "../types";
import { dt, useTitle } from "../util";

const STATUS = { ready: "시작 전", running: "진행 중", finished: "끝남" } as const;

/** 발표회 목록과 새 발표회 만들기. 순서는 서버가 무작위로 섞는다. */
export default function Present() {
  useTitle("발표회");
  const navigate = useNavigate();
  const [list, setList] = useState<Presentation[] | null>(null);
  const [posts, setPosts] = useState<PostSummary[] | null>(null);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [title, setTitle] = useState("프로젝트 발표");
  const [minutes, setMinutes] = useState(5);
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    void api.presentations().then((r) => setList(r.presentations)).catch(() => setList([]));
    void api.list("", 1).then(async (first) => {
      // 발표 대상 고르기용: 모든 글(최대 몇 페이지)
      let all = first.posts;
      for (let p = 2; p <= Math.min(first.pages, 8); p++) all = all.concat((await api.list("", p)).posts);
      setPosts(all);
      setPicked(new Set(all.map((x) => x.id)));
    }).catch(() => setPosts([]));
  }, []);

  function toggle(id: number) {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  }

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!picked.size) return setErrors(["발표할 프로젝트를 하나 이상 골라 주세요."]);
    setBusy(true);
    setErrors([]);
    try {
      const pres = await api.createPresentation({
        title, password, post_ids: [...picked], duration_sec: Math.round(minutes * 60),
      });
      hostPassword.set(pres.id, password);
      navigate(`/present/${pres.id}`);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="hero">
        <h1>발표회</h1>
        <p className="muted">발표할 프로젝트를 고르면 순서를 무작위로 섞습니다. 한 사람당 제한 시간이 끝나면 알림이 울리고, 진행자가 다음 사람으로 넘깁니다.</p>
      </div>

      <Errors messages={errors} />
      <form className="editor present-new" onSubmit={create}>
        <h2 className="section first">새 발표회</h2>
        <div className="row">
          <label>이름 <input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={100} required /></label>
          <label>1인당 발표 시간(분)
            <input type="number" min={1} max={60} step={0.5} value={minutes}
              onChange={(e) => setMinutes(Number(e.target.value))} required />
          </label>
        </div>
        <fieldset className="pick">
          <legend>
            발표할 프로젝트 <span className="muted">({picked.size}/{posts?.length ?? 0})</span>
            {posts && posts.length > 0 && (
              <>
                {" "}<button type="button" className="linkish" onClick={() => setPicked(new Set(posts.map((p) => p.id)))}>모두</button>
                {" · "}<button type="button" className="linkish" onClick={() => setPicked(new Set())}>비우기</button>
              </>
            )}
          </legend>
          {!posts ? <p className="muted">불러오는 중…</p> : posts.length === 0 ? (
            <p className="muted">아직 올라온 프로젝트가 없습니다. <Link to="/posts/new">먼저 올려 주세요.</Link></p>
          ) : (
            <ul>
              {posts.map((p) => (
                <li key={p.id}>
                  <label className="check">
                    <input type="checkbox" checked={picked.has(p.id)} onChange={() => toggle(p.id)} />
                    <span><strong>{p.title}</strong> <span className="muted">· {p.author}</span>
                      {p.slides ? <span className="badge">발표자료</span> : <span className="badge off">자료 없음</span>}</span>
                  </label>
                </li>
              ))}
            </ul>
          )}
        </fieldset>
        <label className="pw">진행자 비밀번호
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={4}
            placeholder="시작·다음 사람·섞기에 필요 (4자 이상)" autoComplete="new-password" />
        </label>
        <div className="actions">
          <button className="btn" disabled={busy}>{busy ? "섞는 중…" : "순서 섞고 만들기"}</button>
        </div>
      </form>

      <h2 className="section">최근 발표회</h2>
      {!list ? <p className="muted">불러오는 중…</p> : list.length === 0 ? <p className="muted">아직 없습니다.</p> : (
        <ul className="pres-list">
          {list.map((p) => (
            <li key={p.id}>
              <Link to={`/present/${p.id}`}><strong>{p.title}</strong></Link>
              <span className={`pill ${p.status}`}>{STATUS[p.status]}</span>
              <span className="muted">
                {p.status === "finished" ? `${p.count}명` : `${Math.min(p.current_index + 1, p.count)}/${p.count}번째`}
                {" · "}1인 {p.duration_sec / 60}분 · {dt(p.created_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
