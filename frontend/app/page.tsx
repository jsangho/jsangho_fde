import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import "./home.css";

export default function HomePage() {
  return (
    <>
      <header className="topbar"><BrandMark /></header>
      <main>
        <h1>무엇을 하시나요?</h1>
        <p className="lede">행사 제안을 내시는 분과 운영팀이 들어가는 곳이 다릅니다.</p>
        <div className="choices">
          <Link className="choice" href="/my/">
            <h2>행사 제안하기</h2>
            <p>처음이면 가입하고, 운영팀 승인 후 제안을 보냅니다. 보낸 제안의 진행 상태도 여기서 봅니다.</p>
            <span className="go">손님 화면으로 →</span>
          </Link>
          <Link className="choice staff" href="/event/">
            <h2>운영팀 화면</h2>
            <p>제안 검토, 장소와 장비 확인, 고객과 업무 관리에 쓰는 화면입니다. 운영 계정으로 로그인합니다.</p>
            <span className="go">운영 화면으로 →</span>
          </Link>
        </div>
        <p className="help">손님이라면 이 페이지를 북마크해 두면 다음에도 바로 들어올 수 있습니다.</p>
      </main>
    </>
  );
}
