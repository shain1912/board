/** frontend/src/types.ts와 같은 API 타입. */
export type VideoKind = "youtube" | "vimeo" | "file" | "link";

export interface Video {
  kind: VideoKind;
  embed_url: string | null;
  thumbnail_url: string | null;
}

export interface Comment {
  id: number;
  post_id: number;
  author: string;
  content: string;
  created_at: string;
}

interface PostBase {
  id: number;
  title: string;
  author: string;
  description: string;
  github_url: string;
  deploy_url: string;
  demo_url: string;
  views: number;
  created_at: string;
  url: string;
  video: Video;
  slides_url: string | null;
  slides: Slides | null;
}

/** 발표자료. file: 올린 웹 슬라이드덱(격리된 페이지), link: 외부 주소 */
export interface Slides {
  kind: "file" | "link";
  url: string;
  embed_url: string;
}

export interface PostSummary extends PostBase {
  comment_count: number;
}

export interface Post extends PostBase {
  updated_at: string;
  comments: Comment[];
}

export interface PostPage {
  posts: PostSummary[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
  q: string;
}

export type PostFields = Pick<Post, "title" | "author" | "description" | "github_url" | "deploy_url" | "demo_url">;

export interface PresentationItem {
  id: number;
  position: number;
  title: string;
  author: string;
  missing: boolean;
  description?: string;
  deploy_url?: string;
  github_url?: string;
  url?: string;
  video?: Video;
  slides?: Slides | null;
}

export type PresentationStatus = "ready" | "running" | "finished";

export interface Presentation {
  id: number;
  title: string;
  duration_sec: number;
  current_index: number;
  count: number;
  status: PresentationStatus;
  started_at: number | null;
  server_time: number;
  remaining_sec: number | null;
  created_at: string;
  url: string;
  order?: PresentationItem[];
}

export type PresentAction = "start" | "next" | "prev" | "restart" | "shuffle" | "check";

export interface Meta {
  fields: { key: keyof PostFields; label: string; max_length: number; kind: "text" | "multiline" | "url" }[];
  password_min_length: number;
  agent_prompt: string;
  links: Record<"llms_txt" | "agent_prompt" | "mcp" | "openapi" | "docs", string>;
}
