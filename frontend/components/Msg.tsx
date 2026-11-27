// 저장 결과 같은 짧은 알림 줄. ok이면 성공 색, 아니면 오류 색.
export default function Msg({ text, ok }: { text?: string | null; ok?: boolean }) {
  return <p className={`msg ${ok ? "ok" : "bad"}`}>{text ?? ""}</p>;
}
