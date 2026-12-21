import { apiFetch, readErrorDetail } from "./api";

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

export type ToolsConfig = {
  allowed_dirs: string[];
  allowed_apps: string[];
  allowed_commands?: string[];
  allowed_extensions: string[];
  allow_write?: boolean;
  write_activation?: {
    requested: boolean;
    enabled: boolean;
    checks: Record<string, boolean>;
  };
  sensitive_enabled?: boolean;
  auth_enabled?: boolean;
};

export type ToolExecuteResponse = {
  tool: string;
  result: Record<string, unknown>;
};

export type ActionStatus =
  | "pending"
  | "approved"
  | "rejected"
  | "executing"
  | "executed"
  | "failed"
  | "expired";

export type ActionLogStatus =
  | "executed"
  | "denied"
  | "failed"
  | "pending"
  | "rejected";

export type PendingAction = {
  id: number;
  tool_name: string;
  permission: ToolPermission;
  arguments: Record<string, unknown>;
  reason: string;
  source: string;
  status: ActionStatus;
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string | null;
  decided_at: string | null;
  executed_at: string | null;
};

export type ActionLogEntry = {
  id: number;
  tool_name: string;
  permission: ToolPermission;
  arguments: Record<string, unknown>;
  approved: boolean;
  status: ActionLogStatus;
  source: string;
  pending_action_id: number | null;
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string | null;
};

export async function getTools(): Promise<ToolsResponse> {
  const response = await apiFetch("/tools");

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<ToolsResponse>;
}

export async function getToolsConfig(): Promise<ToolsConfig> {
  const response = await apiFetch("/tools/config");

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<ToolsConfig>;
}

export async function executeTool(
  name: string,
  args: Record<string, unknown> = {},
  approved = false
): Promise<ToolExecuteResponse> {
  const response = await apiFetch(
    `/tools/${encodeURIComponent(name)}/execute`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ arguments: args, approved }),
    }
  );

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<ToolExecuteResponse>;
}

export async function getPendingActions(
  status?: ActionStatus
): Promise<{ actions: PendingAction[] }> {
  const query = status ? `?status=${encodeURIComponent(status)}` : "";
  const response = await apiFetch(`/actions/pending${query}`);

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<{ actions: PendingAction[] }>;
}

export async function requestAction(
  toolName: string,
  args: Record<string, unknown> = {},
  reason = ""
): Promise<PendingAction> {
  const response = await apiFetch("/actions/request", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      tool_name: toolName,
      arguments: args,
      reason,
    }),
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<PendingAction>;
}

export async function approveAction(
  actionId: number
): Promise<{ action: PendingAction; result: Record<string, unknown> }> {
  const response = await apiFetch(`/actions/${actionId}/approve`, {
    method: "POST",
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<{
    action: PendingAction;
    result: Record<string, unknown>;
  }>;
}

export async function rejectAction(
  actionId: number,
  reason = ""
): Promise<{ action: PendingAction }> {
  const response = await apiFetch(`/actions/${actionId}/reject`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ reason }),
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<{ action: PendingAction }>;
}

export async function getActionLogs(
  limit = 50,
  status?: ActionLogStatus
): Promise<{ logs: ActionLogEntry[] }> {
  const params = new URLSearchParams({ limit: String(limit) });
  if (status) {
    params.set("status", status);
  }
  const response = await apiFetch(`/actions/logs?${params.toString()}`);

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json() as Promise<{ logs: ActionLogEntry[] }>;
}
