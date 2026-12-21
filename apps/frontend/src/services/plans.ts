import { apiFetch, readErrorDetail } from "./api";

export type PlanStep = {
  id: number;
  position: number;
  description: string;
  completed: boolean;
};

export type SavedPlan = {
  id: number;
  goal: string;
  status: string;
  created_at: string;
  steps: PlanStep[];
};

export async function createSavedPlan(goal: string): Promise<SavedPlan> {
  const response = await apiFetch("/plans", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ goal }),
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json();
}

export async function savePlanFromSteps(
  goal: string,
  steps: string[]
): Promise<SavedPlan> {
  const response = await apiFetch("/plans", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ goal, steps }),
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json();
}

export async function getSavedPlans(): Promise<SavedPlan[]> {
  const response = await apiFetch("/plans");

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  const data = await response.json();

  return data.plans;
}

export async function getSavedPlan(id: number): Promise<SavedPlan> {
  const response = await apiFetch(`/plans/${id}`);

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json();
}

export async function updatePlanStep(
  planId: number,
  stepId: number,
  completed: boolean
): Promise<SavedPlan> {
  const response = await apiFetch(`/plans/${planId}/steps/${stepId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ completed }),
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }

  return response.json();
}

export async function deleteSavedPlan(id: number): Promise<void> {
  const response = await apiFetch(`/plans/${id}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(await readErrorDetail(response));
  }
}
