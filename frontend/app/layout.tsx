import type { Metadata, Viewport } from "next";
import "./theme.css";

export const metadata: Metadata = {
  title: "행사 콜 데스크",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
