import { useEffect, useState } from "react";
import { api } from "../api";

let cached: string | null = null;

/** "코딩 에이전트에게 맡기기": 에이전트에 붙여 넣을 프롬프트와 복사 버튼. 문구는 백엔드(/api/v1/meta)가 정한다. */
export default function AgentPrompt() {
  const [prompt, setPrompt] = useState(cached);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!cached) api.meta().then((m) => setPrompt((cached = m.agent_prompt))).catch(() => {});
  }, []);

  async function copy() {
    if (!prompt) return;
    try {
      await navigator.clipboard.writeText(prompt);
    } catch {
      const el = document.getElementById("agent-prompt");
      if (el) {
        const range = document.createRange();
        range.selectNodeContents(el);
        getSelection()?.removeAllRanges();
        getSelection()?.addRange(range);
        document.execCommand("copy");
      }
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <section className="agent" aria-labelledby="agent-title">
      <div className="agent-text">
        <h2 id="agent-title">코딩 에이전트에게 맡기기</h2>
        <p>
          Claude Code·Codex·Cursor 같은 에이전트에 이 프롬프트를 붙여 넣으세요. 에이전트가 프로젝트를 읽고 6개 항목을
          채웁니다. 데모 영상이 없으면 배포된 서비스를 직접 녹화하거나 여러분이 녹화할 수 있게 준비하고, 원하면 5분 발표용 웹 슬라이드덱도 만들어 줍니다. 게시는
          여러분이 확인한 다음에만 합니다.
        </p>
        <div className="agent-actions">
          <button className={`btn copy${copied ? " done" : ""}`} type="button" onClick={copy} disabled={!prompt}>
            {copied ? "복사했습니다 ✓" : "프롬프트 복사"}
          </button>
          <a className="muted" href="/llms.txt" target="_blank">llms.txt 보기 ↗</a>
        </div>
      </div>
      <pre className="agent-prompt" id="agent-prompt" tabIndex={0}>{prompt ?? "불러오는 중…"}</pre>
    </section>
  );
}
