import { useLocalSearchParams } from "expo-router";
import { PresentStage } from "@/screens/present-stage";

export default function PresentStageRoute() {
  const { id } = useLocalSearchParams<{ id: string }>();
  return <PresentStage id={Number(id)} />;
}
