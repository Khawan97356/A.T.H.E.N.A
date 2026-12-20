import { API_URL } from "./api";

export type ToolPermission = "read" | "write" | "sensitive";

export type ToolParameterProperty = {
  type?: string;
  description?: string;
};

export type ToolInfo = {
  name: string;
  description: string;
  permission: ToolPermission;
  parameters: {
    type?: string;
    properties?: Record<string, ToolParameterProperty>;
    required?: string[];
  };
};

export type ToolsResponse = {
  tools: string[];
  details: ToolInfo[];
};

export type ToolExecuteResponse = {
  tool: string;
  result: Record<string, unknown>;
};

export async function getTools(): Promise<ToolsResponse> {
  const response = await fetch(`${API_URL}/tools`);

  if (!response.ok) {
    throw new Error(`Erreur ${response.status} lors du chargement des outils.`);
  }

  return response.json() as Promise<ToolsResponse>;
}

export async function executeTool(
  name: string,
  args: Record<string, unknown> = {},
  approved = false
): Promise<ToolExecuteResponse> {
  const response = await fetch(
    `${API_URL}/tools/${encodeURIComponent(name)}/execute`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ arguments: args, approved }),
    }
  );

  if (!response.ok) {
    let detail = `Erreur ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (typeof body.detail === "string" && body.detail) {
        detail = body.detail;
      }
    } catch {
      // Garde le message HTTP par défaut.
    }
    throw new Error(detail);
  }

  return response.json() as Promise<ToolExecuteResponse>;
}
