"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export default function Home() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const router = useRouter();

  async function handleAnalyze() {
    if (!url.trim()) return;
    setLoading(true);
    setError("");

    try {
      const res = await fetch(`${API_BASE}/api/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel_url: url.trim(), video_count: 10 }),
      });

      if (!res.ok) throw new Error("Failed to start analysis");

      const data = await res.json();
      router.push(`/analyze/${data.job_id}`);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setLoading(false);
    }
  }

  return (
    <main className="flex-1 flex flex-col items-center justify-center px-4">
      <div className="max-w-2xl w-full text-center space-y-8">
        {/* Logo / Title */}
        <div className="space-y-3">
          <h1 className="text-5xl font-bold tracking-tight">
            Thumb<span className="text-red-500">Gen</span> AI
          </h1>
          <p className="text-lg text-gray-400">
            Local thumbnail orchestration for YouTube channels using tagged references and Higgsfield CLI.
          </p>
        </div>

        {/* How it works */}
        <div className="flex gap-6 justify-center text-sm text-gray-500">
          <div className="flex flex-col items-center gap-1">
            <div className="w-8 h-8 rounded-full bg-red-500/20 text-red-400 flex items-center justify-center font-bold">1</div>
            <span>Paste URL</span>
          </div>
          <div className="text-gray-700 self-center">&rarr;</div>
          <div className="flex flex-col items-center gap-1">
            <div className="w-8 h-8 rounded-full bg-red-500/20 text-red-400 flex items-center justify-center font-bold">2</div>
            <span>Learn Style</span>
          </div>
          <div className="text-gray-700 self-center">&rarr;</div>
          <div className="flex flex-col items-center gap-1">
            <div className="w-8 h-8 rounded-full bg-red-500/20 text-red-400 flex items-center justify-center font-bold">3</div>
            <span>Generate</span>
          </div>
        </div>

        {/* Input */}
        <div className="space-y-4">
          <div className="flex gap-3">
            <input
              type="text"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleAnalyze()}
              placeholder="youtube.com/@MrBeast"
              className="flex-1 px-4 py-3 bg-white/5 border border-white/10 rounded-xl text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-red-500/50 focus:border-red-500/50 text-lg"
            />
            <button
              onClick={handleAnalyze}
              disabled={loading || !url.trim()}
              className="px-8 py-3 bg-red-600 hover:bg-red-700 disabled:bg-gray-700 disabled:text-gray-500 rounded-xl font-semibold text-lg transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              {loading ? (
                <span className="flex items-center gap-2">
                  <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                  </svg>
                  Analyzing...
                </span>
              ) : (
                "Analyze"
              )}
            </button>
          </div>

          {error && (
            <p className="text-red-400 text-sm">{error}</p>
          )}

          <p className="text-xs text-gray-600">
            Saves style profiles and generation jobs locally under the project data folder.
          </p>
        </div>

        {/* Features */}
        <div className="grid grid-cols-3 gap-4 pt-8 border-t border-white/5">
          <div className="p-4 rounded-xl bg-white/[0.02] border border-white/5">
            <h3 className="font-semibold text-sm mb-1">Style Analysis</h3>
            <p className="text-xs text-gray-500">
              Reverse-engineers colors, layouts, expressions, typography from your thumbnails
            </p>
          </div>
          <div className="p-4 rounded-xl bg-white/[0.02] border border-white/5">
            <h3 className="font-semibold text-sm mb-1">AI Generation</h3>
            <p className="text-xs text-gray-500">
              Prepares Nano Banana Pro jobs for the local Higgsfield CLI
            </p>
          </div>
          <div className="p-4 rounded-xl bg-white/[0.02] border border-white/5">
            <h3 className="font-semibold text-sm mb-1">Iterate &amp; Download</h3>
            <p className="text-xs text-gray-500">
              Tweak, refine, and export YouTube-ready 1280x720 thumbnails
            </p>
          </div>
        </div>
      </div>
    </main>
  );
}
