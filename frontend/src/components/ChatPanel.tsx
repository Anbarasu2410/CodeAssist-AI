"use client";
import { useState, useRef, useEffect } from "react";
import { Send, Loader2, Bot, User, Code2 } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { vscDarkPlus } from "react-syntax-highlighter/dist/esm/styles/prism";
import { sendChatStream, ChatMessage } from "@/lib/api";
import { useStore } from "@/lib/store";
import clsx from "clsx";

const SUGGESTIONS = [
  "Explain this project",
  "Where is authentication handled?",
  "List all files",
  "Find potential bugs",
  "How does the main function work?",
];

export default function ChatPanel() {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const { activeRepo, messages, isLoading, sessionId, addMessage, setLoading, setSessionId, setPreviewChunks } = useStore();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async (query?: string) => {
    const q = (query || input).trim();
    if (!q || !activeRepo || isLoading) return;
    setInput("");

    addMessage({ role: "user", content: q });
    setLoading(true);

    // Add a placeholder assistant message we'll stream into
    addMessage({ role: "assistant", content: "" });

    try {
      await sendChatStream(
        q,
        activeRepo.repo_id,
        sessionId || undefined,
        (meta) => {
          if (!sessionId) setSessionId(meta.session_id);
          if (meta.chunks?.length) setPreviewChunks(meta.chunks);
          // Patch the last message with metadata
          useStore.getState().updateLastMessage({ intent: meta.intent, tool_used: meta.tool_used, chunks: meta.chunks });
        },
        (token) => {
          useStore.getState().appendToLastMessage(token);
        },
        () => {
          setLoading(false);
        },
        (err) => {
          useStore.getState().updateLastMessage({ content: `Error: ${err}` });
          setLoading(false);
        },
      );
    } catch (err: any) {
      useStore.getState().updateLastMessage({ content: `Error: ${err.message}` });
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full gap-6 text-center">
            <div className="p-4 rounded-full bg-blue-500/10">
              <Bot size={40} className="text-blue-400" />
            </div>
            <div>
              <h2 className="text-xl font-semibold text-white mb-1">AI Codebase Assistant</h2>
              <p className="text-sm text-slate-400">
                {activeRepo ? `Analyzing: ${activeRepo.repo_id.slice(0, 8)}...` : "Select a repository to start"}
              </p>
            </div>
            {activeRepo && (
              <div className="grid grid-cols-1 gap-2 w-full max-w-md">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => handleSend(s)}
                    className="text-left px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm text-slate-300 border border-slate-700 transition-colors"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}

        {isLoading && messages[messages.length - 1]?.content === "" && (
          <div className="flex gap-3 items-start">
            <div className="p-2 rounded-full bg-blue-500/10">
              <Bot size={16} className="text-blue-400" />
            </div>
            <div className="flex items-center gap-2 px-4 py-3 rounded-2xl bg-slate-800 text-slate-400 text-sm">
              <Loader2 size={14} className="animate-spin" />
              Thinking...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-slate-800">
        <div className="flex gap-2 items-end">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); } }}
            placeholder={activeRepo ? "Ask about your codebase..." : "Select a repository first"}
            disabled={!activeRepo || isLoading}
            rows={1}
            className="flex-1 resize-none bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 disabled:opacity-50 max-h-32"
            style={{ minHeight: "48px" }}
          />
          <button
            onClick={() => handleSend()}
            disabled={!input.trim() || !activeRepo || isLoading}
            className="p-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <Send size={16} className="text-white" />
          </button>
        </div>
      </div>
    </div>
  );
}

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";
  return (
    <div className={clsx("flex gap-3 items-start", isUser && "flex-row-reverse")}>
      <div className={clsx("p-2 rounded-full flex-shrink-0", isUser ? "bg-blue-500/20" : "bg-slate-700")}>
        {isUser ? <User size={16} className="text-blue-400" /> : <Bot size={16} className="text-slate-300" />}
      </div>
      <div className={clsx("max-w-[85%] rounded-2xl px-4 py-3 text-sm", isUser ? "bg-blue-600 text-white" : "bg-slate-800 text-slate-200")}>
        {!isUser && message.intent && (
          <div className="flex gap-2 mb-2 flex-wrap">
            <span className="px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300 text-xs">{message.intent}</span>
            {message.tool_used && (
              <span className="px-2 py-0.5 rounded-full bg-purple-500/20 text-purple-300 text-xs flex items-center gap-1">
                <Code2 size={10} /> {message.tool_used}
              </span>
            )}
          </div>
        )}
        <ReactMarkdown
          remarkPlugins={[remarkGfm]}
          components={{
            code({ node, className, children, ...props }: any) {
              const match = /language-(\w+)/.exec(className || "");
              const inline = !match;
              return !inline ? (
                <SyntaxHighlighter style={vscDarkPlus} language={match[1]} PreTag="div" className="rounded-lg my-2 text-xs">
                  {String(children).replace(/\n$/, "")}
                </SyntaxHighlighter>
              ) : (
                <code className="bg-slate-700 px-1 py-0.5 rounded text-xs font-mono" {...props}>{children}</code>
              );
            },
          }}
        >
          {message.content}
        </ReactMarkdown>
        {message.chunks && message.chunks.length > 0 && (
          <div className="mt-2 pt-2 border-t border-slate-700">
            <p className="text-xs text-slate-500">{message.chunks.length} code snippet(s) referenced</p>
          </div>
        )}
      </div>
    </div>
  );
}
