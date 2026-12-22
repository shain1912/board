import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { ApiError } from "../api";
import type { PostFields } from "../types";
import Errors from "./Errors";

export const EMPTY: PostFields = { title: "", author: "", description: "", github_url: "", deploy_url: "", demo_url: "" };

interface Props {
  initial: PostFields;
  submitLabel: string;
  cancelTo: string;
  askPassword: boolean;
  onSubmit: (fields: PostFields, password: string) => Promise<void>;
}

/** 등록·수정 공용 폼. 서버 검증 오류(422)를 위에 모아 보여 주고 입력값은 그대로 둔다. */
export default function PostForm({ initial, submitLabel, cancelTo, askPassword, onSubmit }: Props) {
  const [f, setF] = useState(initial);
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof PostFields) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      await onSubmit(f, password);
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
        <p className="muted note">모든 항목이 필수입니다.</p>
        <div className="row">
          <label>서비스 이름 <input value={f.title} onChange={set("title")} required maxLength={100} placeholder="예: 오늘 뭐 먹지" /></label>
          <label>저자 <input value={f.author} onChange={set("author")} required maxLength={50} placeholder="이름 또는 팀 이름" /></label>
        </div>
        <label>배포 링크 <input type="url" value={f.deploy_url} onChange={set("deploy_url")} required maxLength={500} placeholder="https://my-service.vercel.app" /></label>
        <label>GitHub 링크 <input type="url" value={f.github_url} onChange={set("github_url")} required maxLength={500} placeholder="https://github.com/사용자/저장소" /></label>
        <label>데모 영상 <input type="url" value={f.demo_url} onChange={set("demo_url")} required maxLength={500} placeholder="https://youtu.be/... (YouTube·Vimeo·.mp4·.webm은 바로 재생)" /></label>
        {askPassword && (
          <p className="muted hint">
            영상이 없나요? 위 프롬프트를 에이전트에 붙여 넣으면 서비스를 녹화해 줍니다. 직접 녹화하려면 Windows는{" "}
            <kbd>Win</kbd>+<kbd>Alt</kbd>+<kbd>R</kbd>, macOS는 <kbd>⌘</kbd>+<kbd>Shift</kbd>+<kbd>5</kbd>로 녹화한 뒤
            YouTube에 '일부 공개'로 올려 링크를 넣으세요.
          </p>
        )}
        <label>설명
          <textarea value={f.description} onChange={set("description")} rows={12} required maxLength={10000}
            placeholder="어떤 문제를 푸는 서비스인지, 주요 기능, 사용한 기술, 써 보는 방법을 적어 주세요." />
        </label>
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
