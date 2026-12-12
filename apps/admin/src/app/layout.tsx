import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "JanData Engine — Internal Ingestion & Verification Admin",
  description: "Internal operations console for source management, review queue, and manual imports.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
