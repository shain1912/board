import { useLocalSearchParams } from "expo-router";
import { PostDetail } from "@/screens/post-detail";

export default function PostRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <PostDetail id={Number(id)} />;
}
