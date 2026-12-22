import { Link } from "react-router-dom";
import { useTitle } from "../util";

export default function NotFound() {
  useTitle("찾을 수 없음");
  return (
    <div className="empty">
      찾는 글이나 페이지가 없습니다. <Link to="/">목록으로 돌아가기</Link>
    </div>
  );
}
