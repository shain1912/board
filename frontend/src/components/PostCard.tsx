import { Link } from "react-router-dom";
import type { PostSummary } from "../types";
import { dt } from "../util";

function Thumb({ p }: { p: PostSummary }) {
  if (p.video.thumbnail_url) return <img src={p.video.thumbnail_url} alt={`${p.title} 데모 영상 썸네일`} loading="lazy" />;
  if (p.video.kind === "file" && p.video.embed_url)
    return <video src={`${p.video.embed_url}#t=1`} muted playsInline preload="metadata" aria-label={`${p.title} 데모 영상 첫 장면`} />;
  return <span className="thumb-ph">▶ 데모 영상</span>;
}

export default function PostCard({ p }: { p: PostSummary }) {
  const excerpt = p.description.length > 110 ? p.description.slice(0, 110) + "…" : p.description;
  return (
    <article className="card">
      <Link className="thumb" to={`/posts/${p.id}`}><Thumb p={p} /></Link>
      <div className="card-body">
        <h2><Link to={`/posts/${p.id}`}>{p.title}</Link></h2>
        <p className="by muted">{p.author} · {dt(p.created_at)}</p>
        <p className="excerpt">{excerpt}</p>
        <div className="card-links">
          <a href={p.deploy_url} target="_blank" rel="noopener noreferrer">배포 열기 ↗</a>
          <a href={p.github_url} target="_blank" rel="noopener noreferrer">GitHub ↗</a>
          {p.slides && <Link to={`/posts/${p.id}#slides`} className="badge">발표자료</Link>}
          <span className="muted stat">조회 {p.views}{p.comment_count ? ` · 댓글 ${p.comment_count}` : ""}</span>
        </div>
      </div>
    </article>
  );
}
