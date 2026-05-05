"use client";
import { useEffect, useState } from "react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import { FileCode, X, Bug, Wrench, Loader2 } from "lucide-react";
import { useStore } from "@/lib/store";
import { searchCode, analyzeFile, detectBugs, CodeChunk } from "@/lib/api";
import clsx from "clsx";

export default function CodePreview() {
  const { activeRepo, selectedFile, previewChunks, setPreviewChunks } = useStore();
  const [chunks, setChunks] = useState<CodeChunk[]>([]);
  const [analysis, setAnalysis] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [tab, setTab] = useState<"code" | "analysis">("code");

  useEffect(() => {
    if (!selectedFile || !activeRepo) return;
    setLoading(true);
    setAnalysis(null);
    setTab("code");
    // Search for chunks from this file
    searchCode(selectedFile, activeRepo.repo_id, 20)
      .then((res) => {
        const fileChunks = res.data.results.filter((c) => c.file_path === selectedFile);
        setChunks(fileChunks.length ? fileChunks : res.data.results.slice(0, 5));
      })
      .finally(() => setLoading(false));
  }, [selectedFile, activeRepo]);

  // Show retrieved chunks from chat
  useEffect(() => {
    if (previewChunks.length > 0 && !selectedFile) {
      setChunks(previewChunks);
    }
  }, [previewChunks]);

  const runAnalysis = async () => {
    if (!activeRepo || !selectedFile) return;
    setLoading(true);
    try {
      const res = await analyzeFile(activeRepo.repo_id, selectedFile);
      setAnalysis(res.data);
      setTab("analysis");
    } finally {
      setLoading(false);
    }
  };

  const displayChunks = selectedFile ? chunks : previewChunks;
  const language = displayChunks[0]?.language || "text";
  const combinedCode = displayChunks.map((c) => c.content).join("\n\n");

  if (!activeRepo) {
    return (
      <div className="flex items-center justify-center h-full text-slate-500 text-sm">
        Select a repository
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-2 border-b border-slate-800">
        <div className="flex items-center gap-2 text-sm text-slate-300 truncate">
          <FileCode size={14} className="text-blue-400 flex-shrink-0" />
          <span className="truncate">{selectedFile || "Retrieved Snippets"}</span>
        </div>
        <div className="flex items-center gap-1">
          {selectedFile && (
            <button
              onClick={runAnalysis}
              className="flex items-center gap-1 px-2 py-1 rounded text-xs bg-slate-700 hover:bg-slate-600 text-slate-300"
            >
              <Bug size={11} /> Analyze
            </button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-800">
        {["code", "analysis"].map((t) => (
          <button
            key={t}
            onClick={() => setTab(t as any)}
            className={clsx(
              "px-4 py-2 text-xs capitalize",
              tab === t ? "text-blue-400 border-b-2 border-blue-400" : "text-slate-500 hover:text-slate-300"
            )}
          >
            {t}
          </button>
        ))}
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto">
        {loading && (
          <div className="flex items-center justify-center p-8">
            <Loader2 size={20} className="animate-spin text-slate-500" />
          </div>
        )}

        {!loading && tab === "code" && (
          <div>
            {displayChunks.length === 0 ? (
              <p className="text-sm text-slate-500 p-4">Select a file or ask a question to see code</p>
            ) : (
              displayChunks.map((chunk, i) => (
                <div key={i} className="border-b border-slate-800/50">
                  <div className="flex items-center gap-2 px-3 py-1.5 bg-slate-900/50">
                    <span className="text-xs text-slate-500">{chunk.file_path}</span>
                    {chunk.name && (
                      <span className="px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-300 text-xs">{chunk.name}</span>
                    )}
                    <span className="text-xs text-slate-600 ml-auto">L{chunk.start_line}-{chunk.end_line}</span>
                    {chunk.score !== undefined && (
                      <span className="text-xs text-green-400">{(chunk.score * 100).toFixed(0)}%</span>
                    )}
                  </div>
                  <SyntaxHighlighter
                    style={vscDarkPlus}
                    language={chunk.language || "text"}
                    showLineNumbers
                    startingLineNumber={chunk.start_line || 1}
                    customStyle={{ margin: 0, borderRadius: 0, fontSize: "12px", background: "transparent" }}
                  >
                    {chunk.content}
                  </SyntaxHighlighter>
                </div>
              ))
            )}
          </div>
        )}

        {!loading && tab === "analysis" && !analysis && selectedFile && (
          <div className="flex flex-col items-center justify-center p-8 gap-3">
            <Bug size={24} className="text-slate-600" />
            <p className="text-sm text-slate-500">Click "Analyze" to run static analysis on this file</p>
            <button
              onClick={runAnalysis}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-blue-600 hover:bg-blue-500 text-white"
            >
              <Bug size={12} /> Run Analysis
            </button>
          </div>
        )}

        {!loading && tab === "analysis" && !selectedFile && (
          <div className="flex items-center justify-center p-8">
            <p className="text-sm text-slate-500">Select a file from the explorer to analyze it</p>
          </div>
        )}

        {!loading && tab === "analysis" && analysis && (
          <div className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-xs text-slate-500">{analysis.issues?.length || 0} issue{analysis.issues?.length !== 1 ? "s" : ""} found in <span className="text-slate-300 font-mono">{analysis.file_path}</span></p>
              <button onClick={runAnalysis} className="text-xs text-slate-500 hover:text-slate-300">Re-run</button>
            </div>
            {analysis.issues?.length === 0 && (
              <p className="text-sm text-green-400 flex items-center gap-2">✓ No issues detected</p>
            )}
            {analysis.issues?.map((issue: any, i: number) => (
              <div key={i} className={clsx(
                "p-3 rounded-lg border text-sm",
                issue.severity === "error" ? "border-red-500/30 bg-red-500/10 text-red-300" :
                issue.severity === "warning" ? "border-yellow-500/30 bg-yellow-500/10 text-yellow-300" :
                "border-slate-700 bg-slate-800 text-slate-300"
              )}>
                <div className="flex items-center gap-2 mb-1">
                  <span className={clsx("text-xs font-medium px-1.5 py-0.5 rounded",
                    issue.severity === "error" ? "bg-red-500/20" :
                    issue.severity === "warning" ? "bg-yellow-500/20" : "bg-slate-700"
                  )}>{issue.severity || "info"}</span>
                  <span className="font-mono text-xs opacity-70">{issue.type}</span>
                  {issue.line && <span className="text-xs opacity-50 ml-auto">Line {issue.line}</span>}
                </div>
                <p className="text-xs leading-relaxed">{issue.message}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
