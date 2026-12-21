const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const API_TOKEN_STORAGE_KEY = "athena_api_token";

export { API_URL };

export function getApiToken(): string {
  try {
    return localStorage.getItem(API_TOKEN_STORAGE_KEY)?.trim() ?? "";
  } catch {
    return "";
  }
}

export function setApiToken(token: string): void {
  try {
    const cleaned = token.trim();
    if (cleaned) {
      localStorage.setItem(API_TOKEN_STORAGE_KEY, cleaned);
    } else {
      localStorage.removeItem(API_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Stockage local indisponible.
  }
}

export function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  const token = getApiToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  return headers;
}

export async function readErrorDetail(response: Response): Promise<string> {
  let detail = `Erreur ${response.status}`;
  try {
    const body = (await response.json()) as { detail?: string };
    if (typeof body.detail === "string" && body.detail) {
      detail = body.detail;
    }
  } catch {
    // Garde le message HTTP par défaut.
  }
  return detail;
}

export function apiFetch(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_URL}${path}`, {
    ...init,
    headers: authHeaders(init?.headers),
  });
}

export type AgentInfo = {
  name: string;
  description: string;
  status: string;
};

export type Health = {
  database: boolean;
  ollama: boolean;
  qdrant: boolean;
};

export type MemoryItem = {
  key: string;
  value: string;
};

export type ConversationItem = {
  message: string;
  response: string;
  created_at: string | null;
};

export type SessionItem = {
  session_id: string;
  title: string;
  summary: string;
  message_count: number;
  started_at: string | null;
  updated_at: string | null;
  ended_at: string | null;
};

export type SessionDetail = SessionItem & {
  conversations: ConversationItem[];
};

export type ChatStreamEvent =
  | { type: "tool"; tool: string; result: Record<string, unknown> }
  | { type: "delta"; content: string }
  | { type: "done"; response: string };

type JsonInit = {
  method: string;
  body: unknown;
};

function json({ method, body }: JsonInit): RequestInit {
  return {
    method,
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(path, init);

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<T>;
}

export function sendMessage(message: string, sessionId?: string) {
  return request<{ response: string }>(
    "/chat",
    json({
      method: "POST",
      body: sessionId ? { message, session_id: sessionId } : { message },
    })
  );
}

export async function streamMessage(
  message: string,
  onEvent: (event: ChatStreamEvent) => void,
  sessionId?: string
): Promise<string> {
  const response = await apiFetch(
    "/chat/stream",
    json({
      method: "POST",
      body: sessionId ? { message, session_id: sessionId } : { message },
    })
  );

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  if (!response.body) {
    const fallback = await sendMessage(message, sessionId);
    onEvent({ type: "done", response: fallback.response });
    return fallback.response;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullResponse = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      for (const line of frame.split("\n")) {
        if (!line.startsWith("data:")) continue;
        const raw = line.slice(5).trim();
        if (!raw) continue;

        const event = JSON.parse(raw) as ChatStreamEvent;
        if (event.type === "delta") {
          fullResponse += event.content;
        } else if (event.type === "done") {
          fullResponse = event.response;
        }
        onEvent(event);
      }
    }
  }

  return fullResponse;
}

export function getMemories() {
  return request<{ memories: MemoryItem[] }>("/memories");
}

export function searchMemories(query: string) {
  return request<{ memories: MemoryItem[] }>(
    `/memories/search?q=${encodeURIComponent(query)}`
  );
}

export type SemanticMemoryItem = {
  text: string;
  score: number | null;
};

export function searchSemanticMemories(query: string, limit = 5) {
  return request<{ memories: SemanticMemoryItem[] }>(
    `/memories/semantic?q=${encodeURIComponent(query)}&limit=${limit}`
  );
}

export function addMemory(key: string, value: string) {
  return request<{ success: boolean }>(
    "/memories",
    json({ method: "POST", body: { key, value } })
  );
}

export function deleteMemory(key: string) {
  return request<{ success: boolean }>(`/memories/${encodeURIComponent(key)}`, {
    method: "DELETE",
  });
}

export function updateMemory(key: string, value: string) {
  return request<{ success: boolean }>(
    `/memories/${encodeURIComponent(key)}`,
    json({ method: "PUT", body: { value } })
  );
}

export function getConversations(limit = 20) {
  return request<{ conversations: ConversationItem[] }>(
    `/conversations?limit=${limit}`
  );
}

export function getSessions(limit = 20) {
  return request<{ sessions: SessionItem[] }>(`/sessions?limit=${limit}`);
}

export function getSession(sessionId: string) {
  return request<SessionDetail>(
    `/sessions/${encodeURIComponent(sessionId)}`
  );
}

export function endSession(sessionId: string) {
  return request<SessionItem>(
    `/sessions/${encodeURIComponent(sessionId)}/end`,
    { method: "POST" }
  );
}

export function getAgents() {
  return request<{ agents: AgentInfo[] }>("/agents");
}

export function runAgent(name: string, input: string) {
  return request<{ agent: string; result: Record<string, unknown> }>(
    `/agents/${encodeURIComponent(name)}/run`,
    json({ method: "POST", body: { input } })
  );
}

export function getHealth() {
  return request<Health>("/health");
}

export type VoiceStatus = {
  enabled: boolean;
  recognition: {
    available: boolean;
    model: string;
  };
  synthesis: {
    available: boolean;
    rate: number;
    language: string;
  };
};

export function getVoiceStatus() {
  return request<VoiceStatus>("/voice/status");
}

export async function transcribeAudio(blob: Blob, filename = "voix.webm") {
  const form = new FormData();
  form.append("file", blob, filename);

  const response = await apiFetch("/voice/transcribe", {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<{
    text: string;
    language?: string | null;
    duration?: number | null;
  }>;
}

export async function speakText(text: string): Promise<Blob> {
  const response = await apiFetch(
    "/voice/speak",
    json({ method: "POST", body: { text } })
  );

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.blob();
}

export type PlanResponse = {
  goal: string;
  steps: string[];
};

export async function createPlan(goal: string): Promise<PlanResponse> {
  const response = await apiFetch(
    "/plan",
    json({ method: "POST", body: { goal } })
  );

  if (!response.ok) {
    throw new Error(
      `Erreur lors de la génération du plan : ${await readErrorDetail(response)}`
    );
  }

  const data: PlanResponse = await response.json();

  if (
    typeof data.goal !== "string" ||
    !Array.isArray(data.steps) ||
    !data.steps.every((step) => typeof step === "string")
  ) {
    throw new Error("Réponse du PlannerAgent invalide.");
  }

  return data;
}
