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

export interface Meta {
  fields: { key: keyof PostFields; label: string; max_length: number; kind: "text" | "multiline" | "url" }[];
  password_min_length: number;
  agent_prompt: string;
  links: Record<"llms_txt" | "agent_prompt" | "mcp" | "openapi" | "docs", string>;
}
