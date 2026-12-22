import { router } from "expo-router";
import { Alert } from "react-native";
import { api } from "@/lib/api";
import { passwords } from "@/lib/passwords";
import { EMPTY, PostForm } from "@/screens/post-form";

export default function NewPostRoute() {
  return (
    <PostForm initial={EMPTY} submitLabel="올리기" askPassword onCancel={() => router.back()}
      onSubmit={async (fields, password, slides) => {
        const post = await api.create({ ...fields, ...(slides.kind === "link" ? { slides_url: slides.url } : {}) }, password);
        await passwords.set(post.id, password);
        if (slides.kind === "file") {
          try {
            await api.setSlides(post.id, password, { html: slides.html });
          } catch (e) {
            Alert.alert("발표자료를 올리지 못했습니다", `글은 올라갔습니다. 수정에서 다시 올려 주세요.\n${e instanceof Error ? e.message : e}`);
          }
        }
        router.replace(`/posts/${post.id}`);
      }} />
  );
}
