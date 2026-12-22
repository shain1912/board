import type { Post } from "../types";

export default function VideoPlayer({ post }: { post: Pick<Post, "title" | "demo_url" | "video"> }) {
  const { kind, embed_url } = post.video;
  return (
    <div className="video">
      {(kind === "youtube" || kind === "vimeo") && embed_url ? (
        <iframe src={embed_url} title={`${post.title} 데모 영상`} loading="lazy"
          allow="accelerometer; encrypted-media; gyroscope; picture-in-picture; fullscreen" allowFullScreen />
      ) : kind === "file" && embed_url ? (
        <video src={embed_url} controls preload="metadata" />
      ) : (
        <a className="video-link" href={post.demo_url} target="_blank" rel="noopener noreferrer">▶ 데모 영상 보기 ↗</a>
      )}
    </div>
  );
}
