import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import {
  createSavedPlan,
  getSavedPlans,
  getSavedPlan,
  updatePlanStep,
  deleteSavedPlan,
  type SavedPlan,
} from "../services/plans";

export default function Agents() {
  const [goal, setGoal] = useState("");
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [selectedPlan, setSelectedPlan] = useState<SavedPlan | null>(null);

  const [loading, setLoading] = useState(false);
  const [loadingPlans, setLoadingPlans] = useState(true);
  const [busyStep, setBusyStep] = useState<number | null>(null);
  const [error, setError] = useState("");

  async function loadPlans() {
    setLoadingPlans(true);

    try {
      const summaries = await getSavedPlans();

      setPlans(summaries);

      setSelectedPlan((current) => {
        if (!current) return null;

        return summaries.some((plan) => plan.id === current.id)
          ? current
          : null;
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de charger les plans."
      );
    } finally {
      setLoadingPlans(false);
    }
  }

  useEffect(() => {
    void loadPlans();
  }, []);

  async function handleGeneratePlan(
    event: FormEvent<HTMLFormElement>
  ) {
    event.preventDefault();

    if (!goal.trim() || loading) return;

    setLoading(true);
    setError("");

    try {
      const result = await createSavedPlan(goal.trim());

      setSelectedPlan(result);
      setGoal("");

      await loadPlans();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de générer le plan."
      );
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectPlan(id: number) {
    setError("");

    try {
      const result = await getSavedPlan(id);
      setSelectedPlan(result);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible d'ouvrir le plan."
      );
    }
  }

  async function handleToggleStep(
    planId: number,
    stepId: number,
    completed: boolean
  ) {
    setBusyStep(stepId);
    setError("");

    try {
      const updated = await updatePlanStep(
        planId,
        stepId,
        completed
      );

      setSelectedPlan(updated);
      await loadPlans();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de modifier l'étape."
      );
    } finally {
      setBusyStep(null);
    }
  }

  async function handleDeletePlan(id: number) {
    const confirmed = window.confirm(
      "Supprimer définitivement ce plan ?"
    );

    if (!confirmed) return;

    setError("");

    try {
      await deleteSavedPlan(id);

      if (selectedPlan?.id === id) {
        setSelectedPlan(null);
      }

      await loadPlans();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de supprimer le plan."
      );
    }
  }

  const completedSteps =
    selectedPlan?.steps.filter((step) => step.completed).length ?? 0;

  const totalSteps = selectedPlan?.steps.length ?? 0;

  const progress =
    totalSteps > 0
      ? Math.round((completedSteps / totalSteps) * 100)
      : 0;

  return (
    <div className="mx-auto max-w-6xl space-y-8 p-4 text-white">

      <header>
        <h1 className="text-3xl font-bold text-cyan-400">
          ATHENA Agents
        </h1>

        <p className="mt-2 text-zinc-400">
          Gestionnaire intelligent d'objectifs personnels
        </p>
      </header>

      {/* Agents */}
      <section className="grid gap-4 md:grid-cols-3">
        {[
          {
            name: "Memory Agent",
            description: "Mémoire PostgreSQL et Qdrant",
          },
          {
            name: "Planner Agent",
            description: "Planification intelligente avec Qwen",
          },
          {
            name: "Search Agent",
            description: "Recherche en préparation",
          },
        ].map((agent) => (
          <div
            key={agent.name}
            className="rounded-xl border border-zinc-800 bg-zinc-900 p-5"
          >
            <h2 className="font-semibold text-cyan-400">
              {agent.name}
            </h2>

            <p className="mt-2 text-sm text-zinc-400">
              {agent.description}
            </p>
          </div>
        ))}
      </section>

      {/* Création */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900 p-6">
        <h2 className="mb-4 text-xl font-semibold">
          Créer un objectif
        </h2>

        <form onSubmit={handleGeneratePlan} className="space-y-4">
          <label htmlFor="goal" className="block text-sm">
            Décris ton objectif
          </label>

          <textarea
            id="goal"
            value={goal}
            onChange={(event) => setGoal(event.target.value)}
            placeholder="Exemple : Développer ATHENA Desktop avec React et Rust..."
            maxLength={2000}
            rows={4}
            className="w-full rounded-xl border border-zinc-700 bg-zinc-950 p-4 outline-none focus:border-cyan-500"
          />

          <button
            type="submit"
            disabled={loading || !goal.trim()}
            className="rounded-lg bg-cyan-500 px-6 py-3 font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
          >
            {loading ? "Génération..." : "Générer et enregistrer"}
          </button>
        </form>
      </section>

      {error && (
        <p role="alert" className="rounded-lg bg-red-950 p-4 text-red-300">
          {error}
        </p>
      )}

      {/* Historique */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900 p-6">
        <div className="mb-5 flex items-center justify-between gap-3">
          <h2 className="text-xl font-semibold">
            Mes objectifs
          </h2>

          <button
            type="button"
            onClick={() => void loadPlans()}
            disabled={loadingPlans}
            className="rounded-lg bg-zinc-800 px-4 py-2 text-sm hover:bg-zinc-700 disabled:opacity-50"
          >
            Actualiser
          </button>
        </div>

        {loadingPlans ? (
          <p className="text-zinc-400">Chargement...</p>
        ) : plans.length === 0 ? (
          <p className="text-zinc-400">
            Aucun objectif enregistré.
          </p>
        ) : (
          <div className="space-y-3">
            {plans.map((plan) => (
              <div
                key={plan.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-800 bg-zinc-950 p-4"
              >
                <div>
                  <h3 className="font-medium">{plan.goal}</h3>

                  <p className="mt-1 text-xs text-zinc-500">
                    Statut : {plan.status}
                  </p>
                </div>

                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleSelectPlan(plan.id)}
                    className="rounded-lg bg-cyan-500 px-3 py-2 text-sm font-semibold text-black"
                  >
                    Ouvrir
                  </button>

                  <button
                    type="button"
                    onClick={() => void handleDeletePlan(plan.id)}
                    className="rounded-lg bg-red-900 px-3 py-2 text-sm text-white"
                  >
                    Supprimer
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Plan sélectionné */}
      {selectedPlan && (
        <section className="rounded-2xl border border-cyan-900 bg-zinc-900 p-6">
          <h2 className="text-2xl font-bold text-cyan-400">
            {selectedPlan.goal}
          </h2>

          <div className="mt-6">
            <div className="mb-2 flex justify-between text-sm">
              <span>Progression</span>
              <span>{progress}%</span>
            </div>

            <div
              className="h-3 overflow-hidden rounded-full bg-zinc-800"
              role="progressbar"
              aria-label="Progression du plan"
              aria-valuenow={progress}
              aria-valuemin={0}
              aria-valuemax={100}
            >
              <div
                className="h-full rounded-full bg-cyan-500 transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>

            <p className="mt-2 text-sm text-zinc-400">
              {completedSteps} / {totalSteps} étapes terminées
            </p>
          </div>

          <ol className="mt-6 space-y-3">
            {selectedPlan.steps.map((step) => (
              <li
                key={step.id}
                className="flex items-start gap-4 rounded-xl border border-zinc-800 bg-zinc-950 p-4"
              >
                <input
                  type="checkbox"
                  checked={step.completed}
                  disabled={busyStep !== null}
                  onChange={(event) =>
                    void handleToggleStep(
                      selectedPlan.id,
                      step.id,
                      event.target.checked
                    )
                  }
                  aria-label={`Terminer : ${step.description}`}
                  className="mt-1 h-5 w-5 accent-cyan-500"
                />

                <div>
                  <span className="text-xs text-cyan-400">
                    Étape {step.position}
                  </span>

                  <p
                    className={
                      step.completed
                        ? "mt-1 text-zinc-500 line-through"
                        : "mt-1 text-zinc-200"
                    }
                  >
                    {step.description}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}