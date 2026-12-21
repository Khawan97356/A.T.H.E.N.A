import { useState } from "react";
import type { FormEvent } from "react";
import { createPlan, type PlanResponse } from "../services/api";
import { savePlanFromSteps, type SavedPlan } from "../services/plans";

export default function Plans() {
  const [goal, setGoal] = useState("");
  const [plan, setPlan] = useState<PlanResponse | null>(null);
  const [savedPlan, setSavedPlan] = useState<SavedPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function handleGenerate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const trimmed = goal.trim();

    if (!trimmed || loading) return;

    setLoading(true);
    setError("");
    setPlan(null);
    setSavedPlan(null);

    try {
      const result = await createPlan(trimmed);
      setPlan(result);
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

  async function handleSave() {
    if (!plan || saving) return;

    if (plan.goal.trim().length < 3) {
      setError("L'objectif doit contenir au moins 3 caractères pour être enregistré.");
      return;
    }

    setSaving(true);
    setError("");

    try {
      const saved = await savePlanFromSteps(plan.goal, plan.steps);
      setSavedPlan(saved);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible d'enregistrer le plan."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header>
        <h1 className="text-3xl font-bold text-cyan-400">Panneau de plans</h1>
        <p className="mt-2 text-zinc-400">
          Pose un objectif : ATHENA lance <code>/plan</code> et affiche les
          étapes.
        </p>
      </header>

      <form
        onSubmit={handleGenerate}
        className="space-y-4 rounded-2xl border border-zinc-800 bg-zinc-900 p-6"
      >
        <label htmlFor="plan-goal" className="block text-sm">
          Objectif
        </label>

        <textarea
          id="plan-goal"
          value={goal}
          onChange={(event) => setGoal(event.target.value)}
          placeholder="Exemple : Déployer ATHENA sur mon PC..."
          maxLength={500}
          rows={3}
          className="w-full rounded-xl border border-zinc-700 bg-zinc-950 p-4 outline-none focus:border-cyan-500"
        />

        <button
          type="submit"
          disabled={loading || !goal.trim()}
          className="rounded-lg bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
        >
          {loading ? "Génération..." : "Lancer /plan"}
        </button>
      </form>

      {error && (
        <p role="alert" className="rounded-lg bg-red-950 p-4 text-red-300">
          {error}
        </p>
      )}

      {plan && (
        <section className="rounded-2xl border border-cyan-900 bg-zinc-900 p-6">
          <h2 className="text-xl font-semibold text-cyan-400">{plan.goal}</h2>

          <ol className="mt-4 space-y-2">
            {plan.steps.map((step, index) => (
              <li
                key={`${index}-${step}`}
                className="rounded-xl border border-zinc-800 bg-zinc-950 p-3 text-zinc-200"
              >
                <span className="mr-2 text-xs text-cyan-400">
                  Étape {index + 1}
                </span>
                {step}
              </li>
            ))}
          </ol>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => void handleSave()}
              disabled={saving || savedPlan !== null}
              className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
            >
              {saving
                ? "Enregistrement..."
                : savedPlan
                  ? "Plan enregistré"
                  : "Enregistrer ce plan"}
            </button>

            {savedPlan && (
              <span className="text-sm text-zinc-400">
                Plan #{savedPlan.id} enregistré. Retrouve-le dans la page
                Agents.
              </span>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
