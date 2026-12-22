import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api";
import type { PostFields, Slides } from "../types";
import Errors from "./Errors";

export const EMPTY: PostFields = { title: "", author: "", description: "", github_url: "", deploy_url: "", demo_url: "" };

/** 발표자료 선택. keep: 수정 때 그대로 둠, none: 없음(수정 때는 지움) */
export type SlidesChoice =
  | { kind: "keep" }
  | { kind: "none" }
  | { kind: "file"; html: string; name: string }
  | { kind: "link"; url: string };

const MAX_SLIDES = 3_000_000;

interface Props {
  initial: PostFields;
  currentSlides?: Slides | null;
  submitLabel: string;
  cancelTo: string;
  askPassword: boolean;
  onSubmit: (fields: PostFields, password: string, slides: SlidesChoice) => Promise<void>;
}

function SlidesInput({ current, value, onChange, onError }: {
  current?: Slides | null; value: SlidesChoice; onChange: (v: SlidesChoice) => void; onError: (m: string[]) => void;
}) {
  async function pick(file: File | undefined) {
    if (!file) return;
    if (!/\.html?$/i.test(file.name)) return onError(["발표자료 파일은 .html 웹 슬라이드덱이어야 합니다."]);
    if (file.size > MAX_SLIDES) return onError(["발표자료 파일이 너무 큽니다. (최대 3MB, 이미지는 외부 주소로 넣어 주세요)"]);
    onError([]);
    onChange({ kind: "file", html: await file.text(), name: file.name });
  }
  const tabs: [SlidesChoice["kind"], string][] = [
    ...(current ? [["keep", "지금 것 유지"] as [SlidesChoice["kind"], string]] : []),
    ["file", "웹 슬라이드덱 파일"], ["link", "링크"], ["none", current ? "지우기" : "없음"],
  ];
  return (
    <fieldset className="slides-input">
      <legend>발표자료 <span className="muted">(선택)</span></legend>
      {current && (
        <p className="muted note">
          지금: {current.kind === "file" ? "올린 웹 슬라이드덱" : current.url}{" "}
          <a href={current.url} target="_blank" rel="noopener noreferrer">열기 ↗</a>
        </p>
      )}
      <div className="seg" role="radiogroup" aria-label="발표자료 종류">
        {tabs.map(([k, label]) => (
          <button type="button" key={k} role="radio" aria-checked={value.kind === k}
            className={value.kind === k ? "on" : ""}
            onClick={() => onChange(k === "link" ? { kind: "link", url: current?.kind === "link" ? current.url : "" }
              : k === "file" ? { kind: "file", html: "", name: "" } : { kind: k } as SlidesChoice)}>
            {label}
          </button>
        ))}
      </div>
      {value.kind === "file" && (
        <label className="file">
          <input type="file" accept=".html,.htm,text/html" onChange={(e) => void pick(e.target.files?.[0])} />
          <span className="muted">
            {value.name ? `${value.name} (${Math.ceil(value.html.length / 1024)}KB)` :
              "reveal.js 등으로 만든 HTML 한 파일, 3MB 이내. 이미지는 외부 주소로 넣어 주세요."}
          </span>
        </label>
      )}
      {value.kind === "link" && (
        <input type="url" value={value.url} onChange={(e) => onChange({ kind: "link", url: e.target.value })}
          maxLength={500} placeholder="https://docs.google.com/presentation/d/... (Google Slides·Canva·웹 주소)" />
      )}
      <p className="muted hint">
        슬라이드가 없나요? 위 프롬프트로 에이전트에게 맡기면 README를 읽고 5분 발표용 웹 슬라이드덱을 만들어 올려 줍니다.
      </p>
    </fieldset>
  );
}

/** 등록·수정 공용 폼. 서버 검증 오류(422)를 위에 모아 보여 주고 입력값은 그대로 둔다. */
export default function PostForm({ initial, currentSlides, submitLabel, cancelTo, askPassword, onSubmit }: Props) {
  const [f, setF] = useState(initial);
  const [slides, setSlides] = useState<SlidesChoice>(currentSlides ? { kind: "keep" } : { kind: "none" });
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof PostFields) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (slides.kind === "file" && !slides.html) {
      setErrors(["발표자료 파일을 고르거나 '없음'을 선택해 주세요."]);
      return;
    }
    setBusy(true);
    setErrors([]);
    try {
      await onSubmit(f, password, slides);
    } catch (err) {
      setErrors(err instanceof ApiError ? err.messages : [String(err)]);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Errors messages={errors} />
      <form className="editor" onSubmit={submit}>
        <p className="muted note">발표자료 말고는 모두 필수입니다.</p>
        <div className="row">
          <label>프로젝트 이름 <input value={f.title} onChange={set("title")} required maxLength={100} placeholder="예: 오늘 뭐 먹지" /></label>
          <label>저자 <input value={f.author} onChange={set("author")} required maxLength={50} placeholder="이름 또는 팀 이름" /></label>
        </div>
        <label>배포 링크 <input type="url" value={f.deploy_url} onChange={set("deploy_url")} required maxLength={500} placeholder="https://my-service.vercel.app" /></label>
        <label>GitHub 링크 <input type="url" value={f.github_url} onChange={set("github_url")} required maxLength={500} placeholder="https://github.com/사용자/저장소" /></label>
        <label>데모 영상 <input type="url" value={f.demo_url} onChange={set("demo_url")} required maxLength={500} placeholder="https://youtu.be/... (YouTube·Vimeo·.mp4·.webm은 바로 재생)" /></label>
        {askPassword && (
          <p className="muted hint">
            영상이 없나요? 위 프롬프트를 에이전트에 붙여 넣으면 배포한 서비스를 녹화해 줍니다. 직접 녹화하려면 Windows는{" "}
            <kbd>Win</kbd>+<kbd>Alt</kbd>+<kbd>R</kbd>, macOS는 <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>5</kbd>로 녹화한 뒤
            YouTube에 '일부 공개'로 올려 링크를 넣으세요.
          </p>
        )}
        <label>설명
          <textarea value={f.description} onChange={set("description")} rows={12} required maxLength={10000}
            placeholder="어떤 문제를 푸는 프로젝트인지, 주요 기능, 사용한 기술, 써 보는 방법을 적어 주세요." />
        </label>
        <SlidesInput current={currentSlides} value={slides} onChange={setSlides} onError={setErrors} />
        {askPassword && (
          <label className="pw">비밀번호
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={4}
              placeholder="수정·삭제할 때 필요 (4자 이상)" autoComplete="new-password" />
          </label>
        )}
        <div className="actions">
          <Link className="btn ghost" to={cancelTo}>취소</Link>
          <button className="btn" disabled={busy}>{busy ? "저장 중…" : submitLabel}</button>
        </div>
      </form>
    </>
  );
}
