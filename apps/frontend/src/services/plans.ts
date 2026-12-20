const API_URL = "http://localhost:8000";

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

export async function createSavedPlan(
  goal: string
): Promise<SavedPlan> {
  const response = await fetch(`${API_URL}/plans`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ goal }),
  });

  if (!response.ok) {
    throw new Error("Impossible de créer le plan.");
  }

  return response.json();
}

export async function getSavedPlans(): Promise<SavedPlan[]> {
  const response = await fetch(`${API_URL}/plans`);

  if (!response.ok) {
    throw new Error("Impossible de récupérer les plans.");
  }

  const data = await response.json();

  return data.plans;
}

export async function getSavedPlan(
  id: number
): Promise<SavedPlan> {
  const response = await fetch(`${API_URL}/plans/${id}`);

  if (!response.ok) {
    throw new Error("Plan introuvable.");
  }

  return response.json();
}

export async function updatePlanStep(
  planId: number,
  stepId: number,
  completed: boolean
): Promise<SavedPlan> {
  const response = await fetch(
    `${API_URL}/plans/${planId}/steps/${stepId}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ completed }),
    }
  );

  if (!response.ok) {
    throw new Error("Impossible de modifier l'étape.");
  }

  return response.json();
}

export async function deleteSavedPlan(
  id: number
): Promise<void> {
  const response = await fetch(`${API_URL}/plans/${id}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error("Impossible de supprimer le plan.");
  }
}