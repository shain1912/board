import { useNavigate } from "react-router-dom";
import { api } from "../api";
import AgentPrompt from "../components/AgentPrompt";
import PostForm, { EMPTY } from "../components/PostForm";
import { useTitle } from "../util";

export default function NewPost() {
  useTitle("프로젝트 올리기");
  const navigate = useNavigate();
  return (
    <>
      <h1>프로젝트 올리기</h1>
      <AgentPrompt />
      <PostForm initial={EMPTY} submitLabel="올리기" cancelTo="/" askPassword
        onSubmit={async (fields, password, slides) => {
          const post = await api.create({ ...fields, ...(slides.kind === "link" ? { slides_url: slides.url } : {}) },
            password);
          if (slides.kind === "file") {
            try {
              await api.setSlides(post.id, password, { html: slides.html });
            } catch (e) {
              // 글은 이미 올라갔다. 상세 화면에서 수정으로 다시 올리게 한다.
              alert(`글은 올라갔지만 발표자료 파일을 올리지 못했습니다: ${e instanceof Error ? e.message : e}`);
            }
          }
          navigate(`/posts/${post.id}`);
        }} />
    </>
  );
}
