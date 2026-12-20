const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export { API_URL };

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
  const response = await fetch(`${API_URL}${path}`, init);

  if (!response.ok) {
    throw new Error(`Erreur ${response.status}`);
  }

  return response.json() as Promise<T>;
}

export function sendMessage(message: string) {
  return request<{ response: string }>(
    "/chat",
    json({ method: "POST", body: { message } })
  );
}

export function getMemories() {
  return request<{ memories: MemoryItem[] }>("/memories");
}

export function searchMemories(query: string) {
  return request<{ memories: MemoryItem[] }>(
    `/memories/search?q=${encodeURIComponent(query)}`
  );
}

export function addMemory(key: string, value: string) {
  return request<{ success: boolean }>(
    "/memories",
    json({ method: "POST", body: { key, value } })
  );
}

export function deleteMemory(key: string) {
  return request<{ success: boolean }>(`/memories/${key}`, {
    method: "DELETE",
  });
}

export function updateMemory(key: string, value: string) {
  return request<{ success: boolean }>(
    `/memories/${key}`,
    json({ method: "PUT", body: { value } })
  );
}

export function getConversations(limit = 20) {
  return request<{ conversations: ConversationItem[] }>(
    `/conversations?limit=${limit}`
  );
}

export function getAgents() {
  return request<{ agents: AgentInfo[] }>("/agents");
}

export function getHealth() {
  return request<Health>("/health");
}

export type PlanResponse = {
  goal: string;
  steps: string[];
};

export async function createPlan(
  goal: string
): Promise<PlanResponse> {
  const response = await fetch(
    "http://localhost:8000/plan",
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ goal }),
    }
  );

  if (!response.ok) {
    throw new Error(
      `Erreur lors de la génération du plan : ${response.status}`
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