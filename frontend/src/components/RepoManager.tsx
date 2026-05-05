"use client";
import { useState, useEffect, useRef } from "react";
import { Github, Upload, Loader2, CheckCircle, Clock, Trash2, ChevronDown } from "lucide-react";
import { uploadRepo, indexGithub, getRepoStatus, listRepositories, deleteRepo, Repository } from "@/lib/api";
import { useStore } from "@/lib/store";
import clsx from "clsx";

export default function RepoManager() {
  const [tab, setTab] = useState<"github" | "upload">("github");
  const [githubUrl, setGithubUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [pollingId, setPollingId] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const { activeRepo, repositories, setActiveRepo, setRepositories, clearMessages } = useStore();

  useEffect(() => {
    loadRepos();
  }, []);

  // Poll indexing status
  useEffect(() => {
    if (!pollingId) return;
    const interval = setInterval(async () => {
      try {
        const res = await getRepoStatus(pollingId);
        if (res.data.status === "ready") {
          clearInterval(interval);
          setPollingId(null);
          setMessage(`Indexed ${res.data.chunk_count} chunks successfully`);
          setActiveRepo(res.data);
          loadRepos();
        } else if (res.data.status === "empty") {
          clearInterval(interval);
          setPollingId(null);
          setMessage("Error: No supported files found in this repository");
          loadRepos();
        } else if (res.data.status === "error") {
          clearInterval(interval);
          setPollingId(null);
          setMessage(`Error: ${res.data.error || "Indexing failed"}`);
          loadRepos();
        }
      } catch {} // 404 during startup window is fine — keep polling
    }, 2000);
    return () => clearInterval(interval);
  }, [pollingId]);

  const loadRepos = async () => {
    try {
      const res = await listRepositories();
      setRepositories(res.data.repositories);
    } catch {}
  };

  const handleGithub = async () => {
    if (!githubUrl.trim()) return;
    setLoading(true);
    setMessage("");
    try {
      const res = await indexGithub(githubUrl.trim());
      setPollingId(res.data.repo_id);
      setMessage("Indexing started...");
      setGithubUrl("");
    } catch (err: any) {
      setMessage(`Error: ${err.response?.data?.detail || err.message}`);
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;
    setLoading(true);
    setMessage("");
    try {
      const res = await uploadRepo(files);
      setPollingId(res.data.repo_id);
      setMessage(`Uploading ${files.length} files...`);
    } catch (err: any) {
      setMessage(`Error: ${err.response?.data?.detail || err.message}`);
    } finally {
      setLoading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const handleDelete = async (repoId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    try {
      await deleteRepo(repoId);
      if (activeRepo?.repo_id === repoId) { setActiveRepo(null); clearMessages(); }
      await loadRepos();
    } catch (err: any) {
      setMessage(`Error deleting: ${err.response?.data?.detail || err.message}`);
    }
  };

  return (
    <div className="p-4 space-y-4">
      {/* Tabs */}
      <div className="flex gap-1 bg-slate-800 rounded-lg p-1">
        {(["github", "upload"] as const).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={clsx(
              "flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-md text-xs font-medium transition-colors",
              tab === t ? "bg-slate-700 text-white" : "text-slate-400 hover:text-slate-300"
            )}
          >
            {t === "github" ? <Github size={12} /> : <Upload size={12} />}
            {t === "github" ? "GitHub" : "Upload"}
          </button>
        ))}
      </div>

      {/* GitHub */}
      {tab === "github" && (
        <div className="space-y-2">
          <input
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleGithub()}
            placeholder="https://github.com/owner/repo"
            className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
          />
          <button
            onClick={handleGithub}
            disabled={loading || !githubUrl.trim()}
            className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-sm text-white font-medium flex items-center justify-center gap-2"
          >
            {loading ? <Loader2 size={14} className="animate-spin" /> : <Github size={14} />}
            Index Repository
          </button>
        </div>
      )}

      {/* Upload */}
      {tab === "upload" && (
        <div>
          <input ref={fileRef} type="file" multiple onChange={handleUpload} className="hidden" accept=".py,.js,.ts,.jsx,.tsx,.java,.go,.rs,.cpp,.c,.h,.cs,.rb,.php,.md,.json,.yaml,.yml" />
          <button
            onClick={() => fileRef.current?.click()}
            disabled={loading}
            className="w-full py-8 rounded-lg border-2 border-dashed border-slate-700 hover:border-blue-500 text-sm text-slate-400 hover:text-slate-300 flex flex-col items-center gap-2 transition-colors"
          >
            {loading ? <Loader2 size={20} className="animate-spin" /> : <Upload size={20} />}
            Click to upload files
          </button>
        </div>
      )}

      {message && (
        <p className={clsx("text-xs px-3 py-2 rounded-lg", message.startsWith("Error") ? "bg-red-500/10 text-red-400" : "bg-green-500/10 text-green-400")}>
          {message}
        </p>
      )}

      {/* Repo list */}
      {repositories.length > 0 && (
        <div className="space-y-1">
          <p className="text-xs text-slate-500 font-medium uppercase tracking-wide">Repositories</p>
          {repositories.map((repo) => (
            <div
              key={repo.repo_id}
              onClick={() => { setActiveRepo(repo); clearMessages(); }}
              className={clsx(
                "w-full flex items-center gap-2 px-3 py-2 rounded-lg text-left text-sm transition-colors cursor-pointer",
                activeRepo?.repo_id === repo.repo_id ? "bg-blue-600/20 border border-blue-500/30" : "hover:bg-slate-800 border border-transparent"
              )}
            >
              <StatusIcon status={repo.status} />
              <div className="flex-1 min-w-0">
                <p className="text-slate-200 truncate text-xs font-mono">{repo.repo_id.slice(0, 12)}...</p>
                <p className="text-slate-500 text-xs">{repo.chunk_count} chunks · {repo.source}</p>
              </div>
              <button
                onClick={(e) => handleDelete(repo.repo_id, e)}
                className="p-1 hover:text-red-400 text-slate-600 rounded transition-colors"
                title="Delete repository"
              >
                <Trash2 size={12} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function StatusIcon({ status }: { status: string }) {
  if (status === "ready") return <CheckCircle size={12} className="text-green-400 flex-shrink-0" />;
  if (status === "indexing") return <Loader2 size={12} className="animate-spin text-yellow-400 flex-shrink-0" />;
  return <Clock size={12} className="text-slate-500 flex-shrink-0" />;
}
