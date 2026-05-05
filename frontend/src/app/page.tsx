"use client";
import { useState } from "react";
import { Bot, Files, Code2, Search, BarChart3, Menu, X } from "lucide-react";
import ChatPanel from "@/components/ChatPanel";
import FileExplorer from "@/components/FileExplorer";
import CodePreview from "@/components/CodePreview";
import RepoManager from "@/components/RepoManager";
import SearchPanel from "@/components/SearchPanel";
import clsx from "clsx";

type Panel = "chat" | "search";

export default function Home() {
  const [activePanel, setActivePanel] = useState<Panel>("chat");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [explorerOpen, setExplorerOpen] = useState(true);

  return (
    <div className="flex h-screen bg-slate-950 overflow-hidden">
      {/* Left sidebar: Repo manager + File explorer */}
      <div className={clsx(
        "flex flex-col border-r border-slate-800 transition-all duration-200",
        sidebarOpen ? "w-64" : "w-0 overflow-hidden"
      )}>
        {/* Logo */}
        <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-800">
          <div className="p-1.5 rounded-lg bg-blue-600">
            <Bot size={16} className="text-white" />
          </div>
          <span className="text-sm font-semibold text-white">CodeAssist AI</span>
        </div>

        {/* Repo manager */}
        <div className="border-b border-slate-800">
          <RepoManager />
        </div>

        {/* File explorer */}
        <div className="flex-1 overflow-hidden flex flex-col">
          <div className="flex items-center gap-2 px-4 py-2 border-b border-slate-800">
            <Files size={13} className="text-slate-400" />
            <span className="text-xs font-medium text-slate-400 uppercase tracking-wide">Files</span>
          </div>
          <div className="flex-1 overflow-y-auto">
            <FileExplorer />
          </div>
        </div>
      </div>

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <div className="flex items-center gap-2 px-4 py-2 border-b border-slate-800 bg-slate-950">
          <button onClick={() => setSidebarOpen(!sidebarOpen)} className="p-1.5 rounded hover:bg-slate-800 text-slate-400">
            <Menu size={16} />
          </button>

          {/* Panel tabs */}
          <div className="flex gap-1">
            <TabButton active={activePanel === "chat"} onClick={() => setActivePanel("chat")} icon={<Bot size={13} />} label="Chat" />
            <TabButton active={activePanel === "search"} onClick={() => setActivePanel("search")} icon={<Search size={13} />} label="Search" />
          </div>

          <div className="ml-auto">
            <button onClick={() => setExplorerOpen(!explorerOpen)} className="p-1.5 rounded hover:bg-slate-800 text-slate-400">
              <Code2 size={16} />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 flex overflow-hidden">
          {/* Panel */}
          <div className="flex-1 overflow-hidden">
            {activePanel === "chat" && <ChatPanel />}
            {activePanel === "search" && <SearchPanel />}
          </div>

          {/* Code preview */}
          <div className={clsx(
            "border-l border-slate-800 transition-all duration-200",
            explorerOpen ? "w-[45%]" : "w-0 overflow-hidden"
          )}>
            <CodePreview />
          </div>
        </div>
      </div>
    </div>
  );
}

function TabButton({ active, onClick, icon, label }: { active: boolean; onClick: () => void; icon: React.ReactNode; label: string }) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors",
        active ? "bg-slate-800 text-white" : "text-slate-500 hover:text-slate-300"
      )}
    >
      {icon} {label}
    </button>
  );
}
