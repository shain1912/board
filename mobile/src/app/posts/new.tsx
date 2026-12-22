import { router } from "expo-router";
import { api } from "@/lib/api";
import { passwords } from "@/lib/passwords";
import { EMPTY, PostForm } from "@/screens/post-form";

export default function NewPostRoute() {
  return (
    <PostForm initial={EMPTY} submitLabel="등록" askPassword onCancel={() => router.back()}
      onSubmit={async (fields, password) => {
        const post = await api.create(fields, password);
        await passwords.set(post.id, password);
        router.replace(`/posts/${post.id}`);
      }} />
  );
}
