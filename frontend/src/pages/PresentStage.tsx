import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Errors from "../components/Errors";
import SlidesViewer from "../components/SlidesViewer";
import VideoPlayer from "../components/VideoPlayer";
import { clock, hostPassword } from "../presenter";
import type { PresentAction, Presentation, PresentationItem } from "../types";
import { host, useTitle } from "../util";
import NotFound from "./NotFound";

const POLL_MS = 2000;
const AUTO_NEXT_GRACE = 3; // 시간 종료 뒤 이만큼(초) "시간 종료"를 보여 주고 넘긴다

/** 짧은 알림음. 브라우저는 사용자가 한 번이라도 누른 뒤에만 소리를 낸다. */
function beep(times: number, freq: number) {
  try {
    const ctx = new AudioContext();
    for (let i = 0; i < times; i++) {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.frequency.value = freq;
      o.connect(g).connect(ctx.destination);
      const t = ctx.currentTime + i * 0.35;
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.3, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.28);
      o.start(t);
      o.stop(t + 0.3);
    }
    setTimeout(() => void ctx.close(), times * 400 + 200);
  } catch {
    /* 소리를 못 내도 진행에는 문제없다 */
  }
}

/**
 * 발표 진행 화면. 상태는 서버가 갖고 있고 모든 화면이 2초마다 다시 읽는다.
 * 남은 시간은 서버 시각과의 차이를 보정해 이 화면에서 0.25초마다 계산한다.
 */
export default function PresentStage() {
  const id = Number(useParams().id);
  const [pres, setPres] = useState<Presentation | null>(null);
  const [missing, setMissing] = useState(false);
  const [offset, setOffset] = useState(0); // 서버 시각 - 이 컴퓨터 시각(초)
  const [now, setNow] = useState(() => Date.now() / 1000);
  const [password, setPassword] = useState(() => hostPassword.get(id));
  const [isHost, setIsHost] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [autoNext, setAutoNext] = useState(() => localStorage.getItem("present-auto-next") !== "0");
  const [shuffled, setShuffled] = useState(0);
  const stage = useRef<HTMLDivElement>(null);
  const alerted = useRef<string>("");
  useTitle(pres ? `${pres.title} 발표` : "발표");

  const apply = useCallback((p: Presentation) => {
    setOffset(p.server_time - Date.now() / 1000);
    setPres(p);
  }, []);

  // 상태 읽기(2초마다). 탭이 가려져 있으면 쉰다.
  useEffect(() => {
    let alive = true;
    const load = () => {
      if (document.hidden) return;
      api.presentation(id).then((p) => alive && apply(p)).catch((e) => {
        if (alive && e instanceof ApiError && e.status === 404) setMissing(true);
      });
    };
    load();
    const t = setInterval(load, POLL_MS);
    document.addEventListener("visibilitychange", load);
    return () => {
      alive = false;
      clearInterval(t);
      document.removeEventListener("visibilitychange", load);
    };
  }, [id, apply]);

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now() / 1000), 250);
    return () => clearInterval(t);
  }, []);

  // 저장된 진행자 비밀번호가 맞는지 확인
  useEffect(() => {
    const saved = hostPassword.get(id);
    if (!saved) return;
    api.control(id, "check", saved).then(() => setIsHost(true)).catch(() => hostPassword.clear(id));
  }, [id]);

  const act = useCallback(async (action: PresentAction, expect?: number) => {
    setErrors([]);
    try {
      const p = await api.control(id, action, password, expect);
      apply(p);
      if (action === "shuffle") setShuffled((n) => n + 1);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    }
  }, [id, password, apply]);

  const remaining = pres?.status === "running" && pres.started_at != null
    ? pres.duration_sec - (now + offset - pres.started_at) : null;
  // 경고: 1분 남았을 때. 발표 시간이 짧으면(5분 미만) 마지막 20%.
  const warnAt = pres ? Math.min(60, pres.duration_sec * 0.2) : 60;

  // 1분 남음·시간 종료 알림음, 자동으로 다음 사람
  useEffect(() => {
    if (!pres || remaining == null) return;
    const k = `${pres.current_index}:${pres.started_at}`;
    if (remaining <= warnAt && remaining > 0 && alerted.current !== `${k}:60` && alerted.current !== `${k}:0`) {
      alerted.current = `${k}:60`;
      beep(1, 660);
    }
    if (remaining <= 0 && alerted.current !== `${k}:0` && alerted.current !== `${k}:next`) {
      alerted.current = `${k}:0`;
      beep(3, 880);
    }
    if (isHost && autoNext && remaining <= -AUTO_NEXT_GRACE && alerted.current === `${k}:0`) {
      alerted.current = `${k}:next`;
      void act("next", pres.current_index);
    }
  }, [pres, remaining, warnAt, isHost, autoNext, act]);

  // 진행자 단축키: → 다음, ← 이전, Space 시작
  useEffect(() => {
    if (!isHost) return;
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, select")) return;
      if (e.key === " " && (e.target as HTMLElement).closest("button")) return; // 버튼의 Space는 버튼 몫
      if (e.key === "ArrowRight" || e.key === "PageDown") void act("next", pres?.current_index);
      else if (e.key === "ArrowLeft" || e.key === "PageUp") void act("prev");
      else if (e.key === " " && pres?.status === "ready") { e.preventDefault(); void act("start"); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isHost, act, pres?.current_index, pres?.status]);

  async function unlock(e: FormEvent) {
    e.preventDefault();
    setErrors([]);
    try {
      await api.control(id, "check", password);
      hostPassword.set(id, password);
      setIsHost(true);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    }
  }

  if (missing || !Number.isInteger(id)) return <NotFound />;
  if (!pres?.order) return <div className="stage" aria-busy="true" />;

  const order = pres.order;
  const done = pres.status === "finished";
  const cur: PresentationItem | undefined = done ? undefined : order[pres.current_index];
  const next = done ? undefined : order[pres.current_index + 1];
  const level = remaining == null ? "idle" : remaining <= 0 ? "over" : remaining <= warnAt ? "warn" : "ok";
  const ratio = remaining == null ? (pres.status === "ready" ? 1 : 0) : Math.max(0, Math.min(1, remaining / pres.duration_sec));

  return (
    <div className="stage" ref={stage}>
      <div className="stage-head">
        <div>
          <Link to="/present" className="muted small">← 발표회</Link>
          <h1>{pres.title}</h1>
          <p className="muted small">한 사람당 {clock(pres.duration_sec)} · 순서는 무작위로 섞였습니다</p>
        </div>
        <button type="button" className="btn ghost" onClick={() => void stage.current?.requestFullscreen?.()}>전체 화면</button>
      </div>

      <div className="stage-grid">
        <section className="now" aria-live="polite">
          {done ? (
            <div className="finished">
              <p className="big">🎉 모든 발표가 끝났습니다</p>
              <p className="muted">{order.length}명이 발표했습니다.</p>
            </div>
          ) : cur && (
            <>
              <div className={`timer ${level}`} role="timer" aria-label="남은 시간">
                <div className="who">
                  <span className="pos">{pres.current_index + 1}<small>/{order.length}</small></span>
                  <div>
                    <strong className="ttl">{cur.title}</strong>
                    <span className="muted">{cur.author}</span>
                  </div>
                </div>
                <div className="clock">
                  {pres.status === "ready" ? clock(pres.duration_sec) : clock(remaining ?? 0)}
                  <span className="clock-note">
                    {pres.status === "ready" ? "시작 전" : level === "over" ? "시간 종료" : level === "warn" ? "곧 끝나요" : "남은 시간"}
                  </span>
                </div>
                <div className="bar"><span style={{ width: `${ratio * 100}%` }} /></div>
              </div>

              {cur.missing ? <p className="muted">이 글은 삭제되었습니다. 다음 사람으로 넘겨 주세요.</p> : (
                <>
                  {cur.slides ? <SlidesViewer slides={cur.slides} title={cur.title} className="stage-slides" />
                    : cur.video && <VideoPlayer post={{ title: cur.title, demo_url: cur.deploy_url ?? "", video: cur.video }} />}
                  <div className="card-links stage-links">
                    {cur.deploy_url && <a href={cur.deploy_url} target="_blank" rel="noopener noreferrer">배포 {host(cur.deploy_url)} ↗</a>}
                    {cur.github_url && <a href={cur.github_url} target="_blank" rel="noopener noreferrer">GitHub ↗</a>}
                    <Link to={`/posts/${cur.id}`} target="_blank">글 보기 ↗</Link>
                    {!cur.slides && <span className="muted">발표자료 없음 · 데모 영상을 보여 줍니다</span>}
                  </div>
                </>
              )}
            </>
          )}

          {isHost ? (
            <div className="controls">
              {pres.status === "ready" && <button className="btn big" onClick={() => void act("start")}>▶ 발표 시작</button>}
              {pres.status === "running" && (
                <button className="btn big" onClick={() => void act("next", pres.current_index)}>
                  {next ? `다음 사람: ${next.title} →` : "발표 마치기 ✓"}
                </button>
              )}
              <button className="btn ghost" onClick={() => void act("prev")} disabled={!done && pres.current_index === 0}>← 이전</button>
              {pres.status === "running" && <button className="btn ghost" onClick={() => void act("restart")}>⟲ 시간 다시</button>}
              {!done && <button className="btn ghost" onClick={() => void act("shuffle")}>🔀 남은 순서 섞기</button>}
              <label className="check auto">
                <input type="checkbox" checked={autoNext} onChange={(e) => {
                  setAutoNext(e.target.checked);
                  localStorage.setItem("present-auto-next", e.target.checked ? "1" : "0");
                }} />
                시간이 끝나면 자동으로 다음 사람
              </label>
              <span className="muted small">단축키 → 다음 · ← 이전 · Space 시작</span>
            </div>
          ) : (
            <form className="controls unlock" onSubmit={unlock}>
              <span className="muted small">진행자라면</span>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
                placeholder="진행자 비밀번호" autoComplete="current-password" aria-label="진행자 비밀번호" />
              <button className="btn ghost">진행하기</button>
            </form>
          )}
          <Errors messages={errors} />
        </section>

        <aside className="order" aria-label="발표 순서">
          <h2>발표 순서</h2>
          <ol key={shuffled} className={shuffled ? "shuffled" : ""}>
            {order.map((o, i) => {
              const state = done || i < pres.current_index ? "done" : i === pres.current_index ? "now" : "wait";
              return (
                <li key={`${o.id}-${i}`} className={state} style={{ animationDelay: `${i * 40}ms` }}>
                  <span className="n">{i + 1}</span>
                  <span className="t"><strong>{o.title}</strong><span className="muted">{o.author}</span></span>
                  <span className="s">{state === "done" ? "✓" : state === "now" ? "발표 중" : o.slides ? "📑" : ""}</span>
                </li>
              );
            })}
          </ol>
        </aside>
      </div>
    </div>
  );
}
