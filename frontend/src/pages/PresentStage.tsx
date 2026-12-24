import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api, ApiError } from "../api";
import Errors from "../components/Errors";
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
  const [notice, setNotice] = useState("");
  const stage = useRef<HTMLDivElement>(null);
  const alerted = useRef<string>("");
  useTitle(pres ? `${pres.title} 발표` : "발표");

  // 발표 화면은 창 전체를 덮고 스크롤하지 않는다
  useEffect(() => {
    document.documentElement.classList.add("stage-lock");
    return () => document.documentElement.classList.remove("stage-lock");
  }, []);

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
      if (action === "shuffle" && p.order) {
        const after = p.order[p.current_index + (p.status === "running" ? 1 : 0)];
        setNotice(after ? `남은 순서를 섞었습니다 · 다음 ${after.title}` : "남은 순서를 섞었습니다");
      }
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
    }
  }, [id, password, apply]);

  const remaining = pres?.status === "running" && pres.started_at != null
    ? Math.min(pres.duration_sec, pres.duration_sec - (now + offset - pres.started_at)) : null; // 시계 오차로 시작 직후 5:01이 되지 않게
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

  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(""), 3000);
    return () => clearTimeout(t);
  }, [notice]);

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
  const toggleFullscreen = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void stage.current?.requestFullscreen?.();
  };

  return (
    <div className={`stage ${level}`} ref={stage}>
      <header className="stage-bar">
        <Link to="/present" className="sb-back" title="발표회 목록">←</Link>
        <div className="sb-who">
          {done ? <strong>{pres.title} · 발표 끝</strong> : cur && (
            <>
              <span className="sb-pos">{pres.current_index + 1}/{order.length}</span>
              <strong className="sb-title">{cur.title}</strong>
              <span className="sb-author">{cur.author}</span>
              {next && <span className="sb-next">다음 {next.title}</span>}
            </>
          )}
        </div>

        {!done && (
          <div className="sb-timer" role="timer" aria-label="남은 시간">
            {pres.status === "ready" ? <span className="sb-note">시작 전</span>
              : level === "over" ? <span className="sb-note">시간 종료</span> : null}
            <span className="sb-clock">{pres.status === "ready" ? clock(pres.duration_sec) : clock(remaining ?? 0)}</span>
          </div>
        )}

        <div className="sb-controls">
          {isHost ? (
            <>
              <button type="button" onClick={() => void act("prev")} disabled={!done && pres.current_index === 0}
                title="이전 사람 (←)" aria-label="이전 사람">◀</button>
              {pres.status === "ready" && <button type="button" className="sb-main" onClick={() => void act("start")} title="발표 시작 (Space)">▶ 시작</button>}
              {pres.status === "running" && (
                <button type="button" className="sb-main" onClick={() => void act("next", pres.current_index)} title="다음 사람 (→)">
                  {next ? "다음 ▶" : "마치기 ✓"}
                </button>
              )}
              {pres.status === "running" && <button type="button" onClick={() => void act("restart")} title="지금 사람 시간 다시" aria-label="시간 다시">⟲</button>}
              {!done && <button type="button" onClick={() => void act("shuffle")} title="남은 순서 섞기" aria-label="남은 순서 섞기">⇄</button>}
              <label className="sb-auto" title="시간이 끝나면 3초 뒤 자동으로 다음 사람">
                <input type="checkbox" checked={autoNext} onChange={(e) => {
                  setAutoNext(e.target.checked);
                  localStorage.setItem("present-auto-next", e.target.checked ? "1" : "0");
                }} />
                자동
              </label>
            </>
          ) : (
            <form className="sb-unlock" onSubmit={unlock}>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required
                placeholder="진행자 비밀번호" autoComplete="current-password" aria-label="진행자 비밀번호" />
              <button>진행</button>
            </form>
          )}
          {cur?.slides && <a href={cur.slides.url} target="_blank" rel="noopener noreferrer" title="발표자료 새 창으로">↗</a>}
          <button type="button" onClick={toggleFullscreen} title="전체 화면" aria-label="전체 화면">⛶</button>
        </div>
        <div className="sb-progress" aria-hidden="true"><span style={{ width: `${ratio * 100}%` }} /></div>
      </header>

      {errors.length > 0 && <div className="stage-toast"><Errors messages={errors} /></div>}
      {notice && errors.length === 0 && <div className="stage-toast note" role="status">{notice}</div>}

      <main className="stage-body" aria-live="polite">
        {done ? (
          <div className="stage-msg">
            <p className="big">🎉 모든 발표가 끝났습니다</p>
            <p>{order.length}명이 발표했습니다.</p>
          </div>
        ) : cur?.missing ? (
          <div className="stage-msg"><p>이 글은 삭제되었습니다. 다음 사람으로 넘겨 주세요.</p></div>
        ) : cur?.slides ? (
          <div className="stage-frame">
            <iframe key={cur.slides.embed_url} src={cur.slides.embed_url} title={`${cur.title} 발표자료`}
              sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox allow-presentation allow-forms"
              allow="fullscreen" referrerPolicy="no-referrer" />
          </div>
        ) : cur && (
          <div className="stage-msg">
            {cur.video && <div className="stage-video"><VideoPlayer post={{ title: cur.title, demo_url: cur.deploy_url ?? "", video: cur.video }} /></div>}
            <p className="stage-links">
              발표자료 없음
              {cur.deploy_url && <> · <a href={cur.deploy_url} target="_blank" rel="noopener noreferrer">배포 {host(cur.deploy_url)} ↗</a></>}
              {cur.github_url && <> · <a href={cur.github_url} target="_blank" rel="noopener noreferrer">GitHub ↗</a></>}
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
