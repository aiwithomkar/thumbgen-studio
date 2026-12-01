"use client";

import { useState, useEffect, use, useRef } from "react";
import { useRouter } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

interface VideoMeta {
  id: string;
  title: string;
  views: string;
  published: string;
  thumbnail_url: string | null;
  has_transcript: boolean;
}

interface JobData {
  status: string;
  channel_url?: string;
  channel_id?: string;
  videos?: VideoMeta[];
  style_profile?: Record<string, unknown>;
  error?: string;
}

export default function AnalyzePage({ params }: { params: Promise<{ jobId: string }> }) {
  const { jobId } = use(params);
  const [job, setJob] = useState<JobData | null>(null);
  const router = useRouter();
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    async function poll() {
      try {
        const res = await fetch(`${API_BASE}/api/status/${jobId}`);
        if (!res.ok) return;
        const data: JobData = await res.json();
        setJob(data);

        if (data.status === "complete" || data.status === "error") {
          if (intervalRef.current) clearInterval(intervalRef.current);
        }
      } catch {
        // retry
      }
    }

    poll();
    intervalRef.current = setInterval(poll, 2000);
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [jobId, intervalRef]);

  if (!job) {
    return (
      <main className="flex-1 flex items-center justify-center">
        <div className="animate-pulse text-gray-400">Loading...</div>
      </main>
    );
  }

  if (job.status === "error") {
    return (
      <main className="flex-1 flex items-center justify-center">
        <div className="text-center space-y-4">
          <p className="text-red-400 text-lg">Analysis failed</p>
          <p className="text-gray-500 text-sm">{job.error}</p>
          <button onClick={() => router.push("/")} className="px-4 py-2 bg-white/10 rounded-lg hover:bg-white/20">
            Try again
          </button>
        </div>
      </main>
    );
  }

  const isLoading = job.status !== "complete";
  const profile = job.style_profile as Record<string, Record<string, unknown>> | undefined;

  return (
    <main className="flex-1 px-4 py-8 max-w-6xl mx-auto w-full space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">
            Thumb<span className="text-red-500">Gen</span> AI
          </h1>
          <p className="text-gray-500 text-sm mt-1">
            {job.channel_url || "Channel analysis"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {isLoading ? (
            <div className="flex items-center gap-2 text-yellow-400 text-sm">
              <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              {job.status === "scraping" ? "Scraping videos..." : "Analyzing thumbnails..."}
            </div>
          ) : (
            <span className="text-green-400 text-sm font-medium">Analysis complete</span>
          )}
        </div>
      </div>

      {/* Thumbnail Grid */}
      {job.videos && job.videos.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold">Latest Thumbnails ({job.videos.length})</h2>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {job.videos.map((v) => (
              <div key={v.id} className="group relative rounded-lg overflow-hidden bg-white/5 border border-white/5">
                {v.thumbnail_url ? (
                  <img
                    src={`${API_BASE}${v.thumbnail_url}`}
                    alt={v.title}
                    className="w-full aspect-video object-cover"
                  />
                ) : (
                  <div className="w-full aspect-video bg-gray-800 flex items-center justify-center text-gray-600 text-xs">
                    No thumbnail
                  </div>
                )}
                <div className="absolute inset-0 bg-black/70 opacity-0 group-hover:opacity-100 transition-opacity p-2 flex flex-col justify-end">
                  <p className="text-xs text-white font-medium line-clamp-2">{v.title}</p>
                  <p className="text-xs text-gray-400 mt-1">{v.views} &middot; {v.published}</p>
                  <div className="flex gap-1 mt-1">
                    {v.has_transcript && <span className="text-[10px] bg-green-500/20 text-green-400 px-1.5 rounded">Transcript</span>}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Style Profile */}
      {profile && !isLoading && (
        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Style Profile</h2>

          {/* Quick Summary */}
          <div className="p-4 rounded-xl bg-white/[0.03] border border-white/5 space-y-3">
            <p className="text-gray-300 text-sm italic">
              &quot;{(profile.channel_identity as Record<string, string>)?.overall_vibe || "Style analyzed"}&quot;
            </p>
            <div className="flex gap-3 text-xs">
              <span className="px-2 py-1 rounded bg-white/5">
                Design: {(profile.channel_identity as Record<string, string>)?.design_sophistication || "N/A"}
              </span>
              <span className="px-2 py-1 rounded bg-white/5">
                Consistency: {String((profile.channel_identity as Record<string, unknown>)?.consistency_score || "N/A")}/10
              </span>
              <span className="px-2 py-1 rounded bg-white/5">
                Layout: {(profile.layout_grid as Record<string, string>)?.dominant_composition || "N/A"}
              </span>
            </div>
          </div>

          {/* Color Palette */}
          {profile.color_system && (
            <div className="p-4 rounded-xl bg-white/[0.03] border border-white/5">
              <h3 className="text-sm font-semibold mb-2">Color Palette</h3>
              <div className="flex gap-2">
                {((profile.color_system as Record<string, string[]>)?.primary_colors || []).map((c: string, i: number) => (
                  <div key={i} className="flex flex-col items-center gap-1">
                    <div className="w-10 h-10 rounded-lg border border-white/10" style={{ backgroundColor: c }} />
                    <span className="text-[10px] text-gray-500">{c}</span>
                  </div>
                ))}
                {((profile.color_system as Record<string, string[]>)?.accent_colors || []).map((c: string, i: number) => (
                  <div key={`a${i}`} className="flex flex-col items-center gap-1">
                    <div className="w-10 h-10 rounded-lg border border-white/10 opacity-70" style={{ backgroundColor: c }} />
                    <span className="text-[10px] text-gray-500">{c}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Key Rules */}
          {profile.generation_rules && (
            <div className="grid grid-cols-2 gap-3">
              <div className="p-4 rounded-xl bg-white/[0.03] border border-white/5">
                <h3 className="text-sm font-semibold mb-2 text-green-400">Must Include</h3>
                <ul className="text-xs text-gray-400 space-y-1">
                  {((profile.generation_rules as Record<string, string[]>)?.must_include || []).map((item: string, i: number) => (
                    <li key={i}>&bull; {item}</li>
                  ))}
                </ul>
              </div>
              <div className="p-4 rounded-xl bg-white/[0.03] border border-white/5">
                <h3 className="text-sm font-semibold mb-2 text-red-400">Key Differentiator</h3>
                <p className="text-xs text-gray-400">
                  {(profile.generation_rules as Record<string, string>)?.key_differentiator || "N/A"}
                </p>
              </div>
            </div>
          )}

          {/* Full JSON (collapsible) */}
          <details className="p-4 rounded-xl bg-white/[0.03] border border-white/5">
            <summary className="text-sm font-semibold cursor-pointer text-gray-400 hover:text-white">
              Full Style Profile JSON
            </summary>
            <pre className="mt-3 text-xs text-gray-500 overflow-x-auto max-h-80 overflow-y-auto">
              {JSON.stringify(profile, null, 2)}
            </pre>
          </details>
        </section>
      )}

      {/* Generate Button */}
      {!isLoading && profile && (
        <div className="flex justify-center pt-4">
          <button
            onClick={() => router.push(`/generate?analysis=${jobId}`)}
            className="px-8 py-3 bg-red-600 hover:bg-red-700 rounded-xl font-semibold text-lg transition-colors cursor-pointer"
          >
            Generate Thumbnail &rarr;
          </button>
        </div>
      )}
    </main>
  );
}
