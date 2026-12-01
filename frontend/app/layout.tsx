import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "ThumbGen AI — YouTube Thumbnail Generator",
  description: "AI-powered thumbnail generator that learns your channel's style",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
