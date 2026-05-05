import { create } from "zustand";
import { ChatMessage, CodeChunk, Repository } from "./api";

interface AppState {
  // Repo
  activeRepo: Repository | null;
  repositories: Repository[];
  setActiveRepo: (repo: Repository | null) => void;
  setRepositories: (repos: Repository[]) => void;

  // Chat
  sessionId: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  setSessionId: (id: string) => void;
  addMessage: (msg: ChatMessage) => void;
  appendToLastMessage: (token: string) => void;
  updateLastMessage: (patch: Partial<ChatMessage>) => void;
  setLoading: (v: boolean) => void;
  clearMessages: () => void;

  // File explorer
  files: string[];
  selectedFile: string | null;
  setFiles: (files: string[]) => void;
  setSelectedFile: (file: string | null) => void;

  // Code preview
  previewChunks: CodeChunk[];
  setPreviewChunks: (chunks: CodeChunk[]) => void;
}

export const useStore = create<AppState>((set) => ({
  activeRepo: null,
  repositories: [],
  setActiveRepo: (repo) => set({ activeRepo: repo }),
  setRepositories: (repos) => set({ repositories: repos }),

  sessionId: null,
  messages: [],
  isLoading: false,
  setSessionId: (id) => set({ sessionId: id }),
  addMessage: (msg) => set((s) => ({ messages: [...s.messages, msg] })),
  appendToLastMessage: (token) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length === 0) return s;
      const last = { ...msgs[msgs.length - 1], content: msgs[msgs.length - 1].content + token };
      msgs[msgs.length - 1] = last;
      return { messages: msgs };
    }),
  updateLastMessage: (patch) =>
    set((s) => {
      const msgs = [...s.messages];
      if (msgs.length === 0) return s;
      msgs[msgs.length - 1] = { ...msgs[msgs.length - 1], ...patch };
      return { messages: msgs };
    }),
  setLoading: (v) => set({ isLoading: v }),
  clearMessages: () => set({ messages: [], sessionId: null }),

  files: [],
  selectedFile: null,
  setFiles: (files) => set({ files }),
  setSelectedFile: (file) => set({ selectedFile: file }),

  previewChunks: [],
  setPreviewChunks: (chunks) => set({ previewChunks: chunks }),
}));
