import { useLocalSearchParams } from "expo-router";
import { EditPost } from "@/screens/edit-post";

export default function EditRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <EditPost id={Number(id)} />;
}
