import axios from "axios";

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api",
  timeout: 120000, // 2 min for chat/search (LLM calls can be slow)
});

// Medium timeout for repo operations (GitHub cloning, DB writes)
const repoApi = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api",
  timeout: 30000, // 30s for repo indexing initiation
});

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  chunks?: CodeChunk[];
  intent?: string;
  tool_used?: string;
}

export interface CodeChunk {
  chunk_id: string;
  file_path: string;
  content: string;
  language: string;
  chunk_type: string;
  name?: string;
  start_line: number;
  end_line: number;
  score?: number;
}

export interface Repository {
  repo_id: string;
  status: string;
  chunk_count: number;
  source: string;
  url?: string;
  error?: string;
}

// Repository APIs
export const uploadRepo = (files: File[], repoId?: string) => {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  if (repoId) form.append("repo_id", repoId);
  return repoApi.post("/upload-repo", form);
};

export const indexGithub = (url: string, repoId?: string) =>
  repoApi.post("/index-code", { url, repo_id: repoId });

export const getRepoStatus = (repoId: string) =>
  repoApi.get<Repository>(`/repo/${repoId}/status`);

export const listRepoFiles = (repoId: string) =>
  api.get<{ files: string[] }>(`/repo/${repoId}/files`);

export const listRepositories = () =>
  api.get<{ repositories: Repository[] }>("/repositories");

export const deleteRepo = (repoId: string) =>
  api.delete(`/repo/${repoId}`);

// Chat APIs
export const sendChat = (query: string, repoId: string, sessionId?: string) =>
  api.post<{ answer: string; session_id: string; intent: string; tool_used: string; chunks: CodeChunk[] }>(
    "/chat",
    { query, repo_id: repoId, session_id: sessionId }
  );

/**
 * Streaming chat via SSE. Calls onMeta once with session/intent/chunks,
 * then onToken for each text token, then onDone when complete.
 */
export const sendChatStream = async (
  query: string,
  repoId: string,
  sessionId: string | undefined,
  onMeta: (meta: { session_id: string; intent: string; tool_used: string; chunks: CodeChunk[] }) => void,
  onToken: (token: string) => void,
  onDone: () => void,
  onError: (err: string) => void,
): Promise<void> => {
  const baseURL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";
  const res = await fetch(`${baseURL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, repo_id: repoId, session_id: sessionId }),
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    onError(body.detail || `HTTP ${res.status}`);
    return;
  }

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const data = line.slice(6).trim();
      if (data === "[DONE]") { onDone(); return; }
      try {
        const event = JSON.parse(data);
        if (event.type === "meta") onMeta(event);
        else if (event.type === "token") onToken(event.content);
        else if (event.type === "error") { onError(event.content); return; }
        else if (event.type === "done") { onDone(); return; }
      } catch { /* ignore malformed lines */ }
    }
  }
  onDone();
};

export const getChatHistory = (sessionId: string) =>
  api.get<{ history: ChatMessage[] }>(`/chat/${sessionId}/history`);

// Search APIs
export const searchCode = (query: string, repoId: string, topK = 5) =>
  api.post<{ results: CodeChunk[]; count: number }>("/search", {
    query,
    repo_id: repoId,
    top_k: topK,
  });

// Analyze APIs
export const analyzeFile = (repoId: string, filePath: string) =>
  api.post("/analyze", { repo_id: repoId, file_path: filePath });

export const analyzeCode = (code: string, language: string) =>
  api.post("/analyze", { code, language });

export const detectBugs = (repoId: string, filePath: string) =>
  api.post("/analyze/bugs", { repo_id: repoId, file_path: filePath });

export const getRepoSummary = (repoId: string) =>
  api.get(`/analyze/${repoId}/summary`);

export const getDependencies = (repoId: string, filePath?: string) =>
  api.get(`/analyze/${repoId}/dependencies`, { params: { file_path: filePath } });

export default api;
