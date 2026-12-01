"use client";

import { Suspense, useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

interface Variation {
  label: string;
  base_image_url: string | null;
  final_image_url: string | null;
  base_image_path: string;
  final_image_path: string | null;
  text_suggestion: Record<string, string>;
  quality_report?: {
    overall_score?: number;
    best_use?: string;
    recommended_fix?: string;
  } | null;
}

interface JobData {
  status: string;
  type?: string;
  text_suggestions?: { options: Record<string, string>[] };
  variations?: Variation[];
  creative_brief?: {
    concept?: string;
    emotional_hook?: string;
    text_generation?: {
      mode?: string;
      exact_text?: string;
    };
  };
  reference_manifest?: {
    references?: {
      id?: string;
      image_index?: number;
      prompt_handle?: string;
      role?: string;
      usage?: string;
      label?: string;
      path?: string;
    }[];
  };
  learning_entry?: {
    stage?: string;
    lessons?: string[];
    next_actions?: string[];
  };
  human_feedback?: {
    rating?: number;
    notes?: string;
    tags?: string[];
  }[];
  higgsfield_package?: {
    prompt_path?: string;
    shell_command?: string;
  };
  message?: string;
  error?: string;
}

function GeneratePageContent() {
  const searchParams = useSearchParams();
  const analysisJobId = searchParams.get("analysis") || "";
  const requestedJobId = searchParams.get("job") || "";
  const storageKey = `thumbgen:generateJob:${analysisJobId || "default"}`;
  const formStorageKey = `thumbgen:generateForm:${analysisJobId || "default"}`;
  const [channelUsername, setChannelUsername] = useState("");
  const [transcript, setTranscript] = useState("");
  const [title, setTitle] = useState("");
  const [youtuberFace, setYoutuberFace] = useState("");
  const [guestFace, setGuestFace] = useState("");
  const [topicRefs, setTopicRefs] = useState("");
  const [jobId, setJobId] = useState<string | null>(() => {
    if (typeof window === "undefined") return null;
    return new URLSearchParams(window.location.search).get("job");
  });
  const [job, setJob] = useState<JobData | null>(null);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");
  const [iteratingIdx, setIteratingIdx] = useState<number | null>(null);
  const [learningRating, setLearningRating] = useState(4);
  const [learningNotes, setLearningNotes] = useState("");
  const [learningTags, setLearningTags] = useState("");
  const [savingLearning, setSavingLearning] = useState(false);
  const [learningSaveStatus, setLearningSaveStatus] = useState("");

  const isGenerating = job && !["complete", "error", "prepared", "submitted"].includes(job.status);

  useEffect(() => {
    if (jobId) return;
    const jobFromUrl = requestedJobId || new URLSearchParams(window.location.search).get("job") || "";
    if (jobFromUrl) {
      setJobId(jobFromUrl);
      return;
    }
    const savedJobId = window.localStorage.getItem(storageKey);
    if (savedJobId) {
      setJobId(savedJobId);
    }
  }, [jobId, requestedJobId, storageKey]);

  useEffect(() => {
    const saved = window.localStorage.getItem(formStorageKey);
    if (!saved) return;
    try {
      const data = JSON.parse(saved);
      setChannelUsername(data.channelUsername || "");
      setTitle(data.title || "");
      setTranscript(data.transcript || "");
      setYoutuberFace(data.youtuberFace || "");
      setGuestFace(data.guestFace || "");
      setTopicRefs(data.topicRefs || "");
    } catch { /* ignore stale local form data */ }
  }, [formStorageKey]);

  useEffect(() => {
    window.localStorage.setItem(formStorageKey, JSON.stringify({
      channelUsername,
      title,
      transcript,
      youtuberFace,
      guestFace,
      topicRefs,
    }));
  }, [channelUsername, title, transcript, youtuberFace, guestFace, topicRefs, formStorageKey]);

  // Poll for job status
  const poll = useCallback(async () => {
    if (!jobId) return;
    try {
      const res = await fetch(`${API_BASE}/api/status/${jobId}`);
      if (!res.ok) return;
      const data: JobData = await res.json();
      setJob(data);
      if (data.status === "error") {
        setError(data.error || "Generation failed");
      }
    } catch { /* retry */ }
  }, [jobId]);

  useEffect(() => {
    if (!jobId) return;
    poll(); // immediate first poll
    const interval = setInterval(poll, 3000);
    return () => clearInterval(interval);
  }, [jobId, poll]);

  // Stop polling when complete
  useEffect(() => {
    if (job?.status === "complete" || job?.status === "error") {
      // final poll already done
    }
  }, [job?.status]);

  async function handleGenerate() {
    if (!transcript.trim()) return;
    setError("");
    setJob(null);
    setJobId(null);

    try {
      const refs = [];
      if (youtuberFace.trim()) {
        refs.push({
          role: "host",
          label: "host",
          path: youtuberFace.trim(),
          usage: "identity",
          priority: "required",
        });
      }
      if (guestFace.trim()) {
        refs.push({
          role: "guest",
          label: "guest",
          path: guestFace.trim(),
          usage: "identity",
          priority: "required",
        });
      }

      const res = await fetch(`${API_BASE}/api/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          channel_username: channelUsername.trim(),
          transcript: transcript.trim(),
          video_title: title.trim(),
          analysis_job_id: analysisJobId,
          character_references: refs,
          topic_reference_paths: topicRefs
            .split(/\r?\n/)
            .map((path) => path.trim())
            .filter(Boolean),
          render_text_in_model: true,
        }),
      });

      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || "Failed to start generation");
      }

      const data = await res.json();
      setJobId(data.job_id);
      window.localStorage.setItem(storageKey, data.job_id);
      setJob({ status: "queued", variations: [] });
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    }
  }

  async function handleIterate(imagePath: string, idx: number) {
    if (!feedback.trim()) return;
    setIteratingIdx(idx);

    try {
      const res = await fetch(`${API_BASE}/api/iterate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ image_path: imagePath, feedback: feedback.trim() }),
      });

      if (!res.ok) throw new Error("Iteration failed");

      const data = await res.json();
      if (job) {
        setJob({
          ...job,
          variations: [
            ...(job.variations || []),
            {
              label: "Iterated",
              base_image_url: data.image_url,
              final_image_url: null,
              base_image_path: data.image_path,
              final_image_path: null,
              text_suggestion: {},
            },
          ],
        });
      }
      setFeedback("");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Iteration failed");
    } finally {
      setIteratingIdx(null);
    }
  }

  async function handleSaveLearningFeedback() {
    if (!jobId || !learningNotes.trim()) return;
    setSavingLearning(true);
    setLearningSaveStatus("");

    try {
      const res = await fetch(`${API_BASE}/api/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: jobId,
          rating: learningRating,
          notes: learningNotes.trim(),
          tags: learningTags
            .split(",")
            .map((tag) => tag.trim())
            .filter(Boolean),
        }),
      });

      if (!res.ok) throw new Error("Feedback save failed");
      setLearningSaveStatus("Saved to local learning ledger");
      setLearningNotes("");
      setLearningTags("");
      await poll();
    } catch (e: unknown) {
      setLearningSaveStatus(e instanceof Error ? e.message : "Feedback save failed");
    } finally {
      setSavingLearning(false);
    }
  }

  const statusMessage: Record<string, string> = {
    queued: "Starting up...",
    designing: "Studying style and designing prompt...",
    generating: "Creating thumbnail with Nano Banana Pro...",
    finishing: "Rendering text overlay...",
    prepared: "Higgsfield CLI package prepared.",
    submitted: "Higgsfield job submitted.",
    complete: "Done!",
    error: "Failed",
  };

  const variations = job?.variations || [];
  const textOptions = job?.text_suggestions?.options || [];
  const canPreview = (value: string) => value.startsWith("http://") || value.startsWith("https://") || value.startsWith("/static/");

  return (
    <main className="flex-1 px-4 py-8 max-w-6xl mx-auto w-full space-y-8">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">
            Thumb<span className="text-red-500">Gen</span> AI
          </h1>
          <p className="text-gray-500 text-sm mt-1">Generate thumbnails in your channel&apos;s style</p>
        </div>
        <Link href="/" className="text-sm text-gray-500 hover:text-white transition-colors">&larr; New channel</Link>
      </div>

      {/* Input Section */}
      <section className="space-y-4">
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-300">Channel Username</label>
          <input
            type="text"
            value={channelUsername}
            onChange={(e) => setChannelUsername(e.target.value)}
            placeholder="@yourchannel"
            className="w-full px-4 py-2 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50"
          />
        </div>
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-300">Video Title (optional)</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="My Epic New Video Title"
            className="w-full px-4 py-2 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50"
          />
        </div>
        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-300">Video Transcript / Topic</label>
          <textarea
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Paste your video transcript here, or describe what the video is about..."
            rows={6}
            className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50 resize-y"
          />
        </div>
        {/* Face References */}
        <div className="grid grid-cols-2 gap-4">
          <div className="space-y-2">
            <label className="text-sm font-medium text-gray-300">Host Reference (local path)</label>
            <input
              type="text"
              value={youtuberFace}
              onChange={(e) => setYoutuberFace(e.target.value)}
              placeholder="/absolute/path/to/host.png"
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50"
            />
            {youtuberFace && canPreview(youtuberFace) && <img src={youtuberFace} alt="Host reference" className="w-16 h-16 rounded-lg object-cover border border-white/10" />}
          </div>
          <div className="space-y-2">
            <label className="text-sm font-medium text-gray-300">Guest / Subject Reference (local path)</label>
            <input
              type="text"
              value={guestFace}
              onChange={(e) => setGuestFace(e.target.value)}
              placeholder="/absolute/path/to/guest.png"
              className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50"
            />
            {guestFace && canPreview(guestFace) && <img src={guestFace} alt="Guest reference" className="w-16 h-16 rounded-lg object-cover border border-white/10" />}
          </div>
        </div>
        <p className="text-xs text-gray-600">
          Local paths are sent to the backend as tagged identity references. The image model receives them through the local Higgsfield CLI, not the frontend.
        </p>

        <div className="space-y-2">
          <label className="text-sm font-medium text-gray-300">Topic Reference Paths</label>
          <textarea
            value={topicRefs}
            onChange={(e) => setTopicRefs(e.target.value)}
            placeholder="/absolute/path/to/china-india-map.png&#10;/absolute/path/to/parliament.jpg"
            rows={3}
            className="w-full px-4 py-3 bg-white/5 border border-white/10 rounded-lg text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50 resize-y text-sm"
          />
        </div>

        <button
          onClick={handleGenerate}
          disabled={!!isGenerating || !transcript.trim()}
          className="px-8 py-3 bg-red-600 hover:bg-red-700 disabled:bg-gray-700 disabled:text-gray-500 rounded-xl font-semibold transition-colors cursor-pointer disabled:cursor-not-allowed"
        >
          {isGenerating ? (
            <span className="flex items-center gap-2">
              <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
              {statusMessage[job?.status || ""] || "Working..."}
            </span>
          ) : (
            "Generate Thumbnail"
          )}
        </button>
        {error && <p className="text-red-400 text-sm">{error}</p>}
      </section>

      {/* Progress Bar */}
      {isGenerating && (
        <div className="space-y-2">
          <div className="flex justify-between text-xs text-gray-500">
            <span>{statusMessage[job?.status || ""] || "Working..."}</span>
            <span>{variations.length} / 1 thumbnail</span>
          </div>
          <div className="w-full bg-white/5 rounded-full h-2">
            <div
              className="bg-red-500 h-2 rounded-full transition-all duration-500"
              style={{ width: `${Math.max(12, variations.length * 100)}%` }}
            />
          </div>
        </div>
      )}

      {/* Text Suggestions */}
      {textOptions.length > 0 && (
        <div className="p-4 rounded-xl bg-white/[0.03] border border-white/5 space-y-2">
          <h3 className="text-sm font-semibold text-gray-300">Text Suggestions</h3>
          <div className="flex flex-wrap gap-2">
            {textOptions.map((opt, i) => (
              <span key={i} className="px-3 py-1.5 bg-red-500/10 text-red-400 rounded-lg text-sm font-bold">
                {opt.primary_text}
              </span>
            ))}
          </div>
        </div>
      )}

      {job?.higgsfield_package && (
        <section className="p-4 rounded-xl bg-white/[0.03] border border-white/5 space-y-3">
          <h3 className="text-sm font-semibold text-gray-300">Higgsfield CLI Package</h3>
          {job.creative_brief?.concept && (
            <p className="text-xs text-gray-400">{job.creative_brief.concept}</p>
          )}
          {job.creative_brief?.text_generation?.mode && (
            <p className="text-xs text-gray-500">
              Text mode: {job.creative_brief.text_generation.mode}
              {job.creative_brief.text_generation.exact_text ? ` · ${job.creative_brief.text_generation.exact_text}` : ""}
            </p>
          )}
          {job.higgsfield_package.prompt_path && (
            <p className="text-xs text-gray-500">Prompt: {job.higgsfield_package.prompt_path}</p>
          )}
          {job.higgsfield_package.shell_command && (
            <pre className="text-xs text-gray-400 whitespace-pre-wrap overflow-x-auto bg-black/30 rounded-lg p-3">
              {job.higgsfield_package.shell_command}
            </pre>
          )}
          {job.message && <p className="text-xs text-gray-500">{job.message}</p>}
          {(job.reference_manifest?.references?.length || 0) > 0 && (
            <div className="flex flex-wrap gap-2">
              {job.reference_manifest?.references?.slice(0, 14).map((ref, i) => (
                <span key={ref.id || i} className="px-2 py-1 rounded-md bg-black/30 text-[11px] text-gray-400">
                  {ref.prompt_handle || `@image ${ref.image_index || i + 1}`} · {ref.usage}:{ref.role}
                </span>
              ))}
            </div>
          )}
          {job.learning_entry && (
            <div className="rounded-lg bg-black/20 border border-white/5 p-3 space-y-2">
              <p className="text-xs font-semibold text-gray-300">Learning Log: {job.learning_entry.stage || "recorded"}</p>
              {(job.learning_entry.lessons || []).slice(0, 2).map((lesson, i) => (
                <p key={i} className="text-xs text-gray-500">{lesson}</p>
              ))}
            </div>
          )}
        </section>
      )}

      {jobId && job && ["complete", "prepared", "submitted", "error"].includes(job.status) && (
        <section className="p-4 rounded-xl bg-white/[0.03] border border-white/5 space-y-3">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold text-gray-300">Generation Learning</h3>
              <p className="text-xs text-gray-500">Save your judgement so the weekly agent review can improve prompts.</p>
            </div>
            {(job.human_feedback?.length || 0) > 0 && (
              <span className="text-xs text-gray-500">{job.human_feedback?.length} saved</span>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {[1, 2, 3, 4, 5].map((rating) => (
              <button
                key={rating}
                onClick={() => setLearningRating(rating)}
                className={`w-9 h-9 rounded-lg text-sm font-semibold transition-colors ${
                  learningRating === rating ? "bg-red-600 text-white" : "bg-white/10 text-gray-400 hover:bg-white/20"
                }`}
              >
                {rating}
              </button>
            ))}
          </div>
          <textarea
            value={learningNotes}
            onChange={(e) => setLearningNotes(e.target.value)}
            placeholder="What worked or failed? Mention face likeness, channel style, text accuracy, lighting, map/object visibility."
            rows={3}
            className="w-full px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder-gray-600 focus:outline-none focus:ring-2 focus:ring-red-500/50 resize-y"
          />
          <div className="flex flex-col sm:flex-row gap-2">
            <input
              type="text"
              value={learningTags}
              onChange={(e) => setLearningTags(e.target.value)}
              placeholder="tags: likeness, text, lighting"
              className="flex-1 px-3 py-2 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder-gray-600 focus:outline-none"
            />
            <button
              onClick={handleSaveLearningFeedback}
              disabled={savingLearning || !learningNotes.trim()}
              className="px-4 py-2 bg-white/10 hover:bg-white/20 disabled:opacity-50 rounded-lg text-sm transition-colors cursor-pointer disabled:cursor-not-allowed"
            >
              {savingLearning ? "Saving..." : "Save Learning"}
            </button>
          </div>
          {learningSaveStatus && <p className="text-xs text-gray-500">{learningSaveStatus}</p>}
        </section>
      )}

      {/* Thumbnail Grid — shows thumbnails as they arrive */}
      {variations.length > 0 && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">Generated Thumbnail</h2>
            {!isGenerating && (
              <button
                onClick={handleGenerate}
                className="px-4 py-1.5 bg-white/10 hover:bg-white/20 rounded-lg text-sm transition-colors cursor-pointer"
              >
                Regenerate
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {variations.map((v, i) => (
              <div key={i} className="rounded-xl bg-white/[0.03] border border-white/5 overflow-hidden">
                <div className="p-3 border-b border-white/5 flex items-center justify-between">
                  <span className="text-sm font-semibold">{v.label}</span>
                  {(v.final_image_url || v.base_image_url) && (
                    <a
                      href={`${API_BASE}${v.final_image_url || v.base_image_url}`}
                      download
                      className="text-xs text-red-400 hover:text-red-300"
                    >
                      Download
                    </a>
                  )}
                </div>

                {(v.final_image_url || v.base_image_url) ? (
                  <img
                    src={`${API_BASE}${v.final_image_url || v.base_image_url}`}
                    alt={v.label}
                    className="w-full aspect-video object-cover"
                  />
                ) : (
                  <div className="w-full aspect-video bg-gray-800 flex items-center justify-center text-gray-600">
                    Generation failed
                  </div>
                )}

                {v.quality_report && (
                  <div className="px-3 py-2 border-t border-white/5 text-xs text-gray-400">
                    <span className="font-semibold text-gray-200">
                      QA {v.quality_report.overall_score ?? "N/A"}/100
                    </span>
                    {v.quality_report.best_use && <span> · {v.quality_report.best_use}</span>}
                    {v.quality_report.recommended_fix && (
                      <p className="mt-1 text-gray-500">{v.quality_report.recommended_fix}</p>
                    )}
                  </div>
                )}

                {/* Iterate controls */}
                {v.base_image_path && (
                  <div className="p-3 border-t border-white/5">
                    <div className="flex gap-2">
                      <input
                        type="text"
                        placeholder="Make it more dramatic..."
                        value={feedback}
                        onChange={(e) => setFeedback(e.target.value)}
                        className="flex-1 px-3 py-1.5 bg-white/5 border border-white/10 rounded-lg text-sm text-white placeholder-gray-600 focus:outline-none"
                      />
                      <button
                        onClick={() => handleIterate(v.base_image_path, i)}
                        disabled={iteratingIdx === i || !feedback.trim()}
                        className="px-3 py-1.5 bg-white/10 hover:bg-white/20 disabled:opacity-50 rounded-lg text-sm transition-colors cursor-pointer disabled:cursor-not-allowed"
                      >
                        {iteratingIdx === i ? "..." : "Iterate"}
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}
    </main>
  );
}

export default function GeneratePage() {
  return (
    <Suspense fallback={<main className="flex-1 px-4 py-8 max-w-6xl mx-auto w-full">Loading...</main>}>
      <GeneratePageContent />
    </Suspense>
  );
}
