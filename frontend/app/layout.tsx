import type { Metadata, Viewport } from "next";
import "./theme.css";

export const metadata: Metadata = {
  title: "DeskCue 데스큐",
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
