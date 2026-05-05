"use client";
import { useState } from "react";
import { Search, Loader2, FileCode } from "lucide-react";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import { searchCode, CodeChunk } from "@/lib/api";
import { useStore } from "@/lib/store";
import clsx from "clsx";

export default function SearchPanel() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<CodeChunk[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);
  const { activeRepo, setSelectedFile, setPreviewChunks } = useStore();

  const handleSearch = async () => {
    if (!query.trim() || !activeRepo) return;
    setLoading(true);
    setSearched(true);
    try {
      const res = await searchCode(query, activeRepo.repo_id, 10);
      setResults(res.data.results);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Search bar */}
      <div className="p-4 border-b border-slate-800">
        <div className="flex gap-2">
          <div className="flex-1 relative">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSearch()}
              placeholder="Search code semantically..."
              disabled={!activeRepo}
              className="w-full bg-slate-800 border border-slate-700 rounded-lg pl-9 pr-4 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 disabled:opacity-50"
            />
          </div>
          <button
            onClick={handleSearch}
            disabled={!query.trim() || !activeRepo || loading}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-40 text-sm text-white"
          >
            {loading ? <Loader2 size={14} className="animate-spin" /> : "Search"}
          </button>
        </div>
      </div>

      {/* Results */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {loading && (
          <div className="flex items-center justify-center p-8">
            <Loader2 size={20} className="animate-spin text-slate-500" />
          </div>
        )}

        {!loading && searched && results.length === 0 && (
          <p className="text-sm text-slate-500 text-center py-8">No results found</p>
        )}

        {!loading && results.map((chunk, i) => (
          <div
            key={i}
            className="border border-slate-800 rounded-xl overflow-hidden hover:border-slate-700 cursor-pointer transition-colors"
            onClick={() => { setSelectedFile(chunk.file_path); setPreviewChunks([chunk]); }}
          >
            <div className="flex items-center gap-2 px-3 py-2 bg-slate-900">
              <FileCode size={13} className="text-blue-400" />
              <span className="text-xs text-slate-300 truncate flex-1">{chunk.file_path}</span>
              {chunk.name && (
                <span className="px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300 text-xs">{chunk.name}</span>
              )}
              <span className="text-xs text-slate-500">L{chunk.start_line}</span>
              {chunk.score !== undefined && (
                <span className={clsx("text-xs font-medium", chunk.score > 0.7 ? "text-green-400" : "text-yellow-400")}>
                  {(chunk.score * 100).toFixed(0)}%
                </span>
              )}
            </div>
            <SyntaxHighlighter
              style={vscDarkPlus}
              language={chunk.language || "text"}
              customStyle={{ margin: 0, borderRadius: 0, fontSize: "11px", maxHeight: "150px", background: "transparent" }}
            >
              {chunk.content.slice(0, 500)}
            </SyntaxHighlighter>
          </div>
        ))}
      </div>
    </div>
  );
}
