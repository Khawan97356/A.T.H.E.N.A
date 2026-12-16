const API_URL = "http://localhost:8000";

export async function sendMessage(message: string) {
  const response = await fetch(`${API_URL}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      message,
    }),
  });

  return response.json();
}

export async function getMemories() {
  const response = await fetch(
    "http://localhost:8000/memories"
  );
  
  return response.json();
}

export async function deleteMemory(key: string) {
  const response = await fetch(
    `http://localhost:8000/memories/${key}`,
    {
      method: "DELETE",
    }
  );

  return response.json();
}

export async function updateMemory(
  key: string,
  value: string
) {
  const response = await fetch(
    `http://localhost:8000/memories/${key}`,
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        value,
      }),
    }
  );

  return response.json();
}

export async function getAgents() {
  const response = await fetch(
    "http://localhost:8000/agents"
  );

  return response.json();
}
