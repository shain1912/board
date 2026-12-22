import { useRef } from "react";
import type { Slides } from "../types";

/**
 * 발표자료 보기. 올린 파일은 서버가 격리(sandbox)해서 주고, iframe에도 sandbox를 걸어 게시판에 손대지 못하게 한다.
 * 링크는 사이트가 임베드를 막으면 빈 화면이 될 수 있어 "새 창으로" 링크를 항상 함께 둔다.
 */
export default function SlidesViewer({ slides, title, className = "" }: { slides: Slides; title: string; className?: string }) {
  const box = useRef<HTMLDivElement>(null);
  return (
    <div className={`slides ${className}`}>
      <div className="slides-frame" ref={box}>
        <iframe key={slides.embed_url} src={slides.embed_url} title={`${title} 발표자료`} loading="lazy"
          sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox allow-presentation allow-forms"
          allow="fullscreen" referrerPolicy="no-referrer" />
      </div>
      <div className="slides-bar">
        <span className="muted">발표자료 · {slides.kind === "file" ? "웹 슬라이드덱" : new URL(slides.url).hostname}</span>
        <button type="button" className="linkish" onClick={() => void box.current?.requestFullscreen?.()}>전체 화면</button>
        <a href={slides.url} target="_blank" rel="noopener noreferrer">새 창으로 ↗</a>
      </div>
    </div>
  );
}
