import { useNavigate } from "react-router-dom";
import { api } from "../api";
import AgentPrompt from "../components/AgentPrompt";
import PostForm, { EMPTY } from "../components/PostForm";
import { useTitle } from "../util";

export default function NewPost() {
  useTitle("서비스 등록");
  const navigate = useNavigate();
  return (
    <>
      <h1>서비스 등록</h1>
      <AgentPrompt />
      <PostForm initial={EMPTY} submitLabel="등록" cancelTo="/" askPassword
        onSubmit={async (fields, password) => {
          const post = await api.create(fields, password);
          navigate(`/posts/${post.id}`);
        }} />
    </>
  );
}
