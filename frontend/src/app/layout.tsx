import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Codebase Assistant",
  description: "RAG-powered AI assistant for understanding codebases",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
