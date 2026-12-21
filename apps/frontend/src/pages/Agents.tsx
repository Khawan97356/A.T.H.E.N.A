import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { getAgents, runAgent, type AgentInfo } from "../services/api";
import {
  createSavedPlan,
  getSavedPlans,
  getSavedPlan,
  updatePlanStep,
  deleteSavedPlan,
  type SavedPlan,
} from "../services/plans";

export default function Agents() {
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [selectedAgent, setSelectedAgent] = useState("search_agent");
  const [agentInput, setAgentInput] = useState("");
  const [agentResult, setAgentResult] = useState<Record<string, unknown> | null>(null);
  const [runningAgent, setRunningAgent] = useState(false);

  const [goal, setGoal] = useState("");
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [selectedPlan, setSelectedPlan] = useState<SavedPlan | null>(null);

  const [loading, setLoading] = useState(false);
  const [loadingPlans, setLoadingPlans] = useState(true);
  const [busyStep, setBusyStep] = useState<number | null>(null);
  const [error, setError] = useState("");

  async function loadAgents() {
    try {
      const data = await getAgents();
      setAgents(data.agents);
      if (
        data.agents.length > 0 &&
        !data.agents.some((agent) => agent.name === selectedAgent)
      ) {
        setSelectedAgent(data.agents[0].name);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de charger la liste des agents."
      );
    }
  }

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
    void loadAgents();
    void loadPlans();
  }, []);

  async function handleRunAgent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!agentInput.trim() || !selectedAgent || runningAgent) return;

    setRunningAgent(true);
    setError("");
    setAgentResult(null);

    try {
      const response = await runAgent(selectedAgent, agentInput.trim());
      setAgentResult(response.result);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Impossible d'exécuter ${selectedAgent}.`
      );
    } finally {
      setRunningAgent(false);
    }
  }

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
        {(agents.length > 0
          ? agents
          : [
              {
                name: "memory_agent",
                description: "Mémoire PostgreSQL et Qdrant",
                status: "ready",
              },
              {
                name: "planner_agent",
                description: "Planification intelligente avec Qwen",
                status: "ready",
              },
              {
                name: "search_agent",
                description: "Recherche dans la documentation locale",
                status: "ready",
              },
            ]
        ).map((agent) => (
          <div
            key={agent.name}
            className="rounded-xl border border-zinc-800 bg-zinc-900 p-5"
          >
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-mono font-semibold text-cyan-400">
                {agent.name}
              </h2>
              <span className="rounded-full border border-zinc-700 px-2 py-0.5 text-xs text-zinc-300">
                {agent.status}
              </span>
            </div>

            <p className="mt-2 text-sm text-zinc-400">
              {agent.description}
            </p>
          </div>
        ))}
      </section>

      {/* Exécution directe d'un agent */}
      <section className="rounded-2xl border border-zinc-800 bg-zinc-900 p-6">
        <h2 className="mb-4 text-xl font-semibold">
          Exécuter un agent
        </h2>

        <form onSubmit={handleRunAgent} className="space-y-4">
          <div className="grid gap-4 md:grid-cols-[220px_1fr]">
            <select
              aria-label="Agent à exécuter"
              value={selectedAgent}
              onChange={(event) => setSelectedAgent(event.target.value)}
              className="rounded-xl border border-zinc-700 bg-zinc-950 px-3 py-3 text-sm outline-none focus:border-cyan-500"
            >
              {(agents.length > 0
                ? agents.map((agent) => agent.name)
                : ["memory_agent", "planner_agent", "search_agent"]
              ).map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>

            <input
              type="text"
              value={agentInput}
              onChange={(event) => setAgentInput(event.target.value)}
              placeholder="Entrée pour l'agent (ex. qdrant, nom, objectif...)"
              maxLength={500}
              className="rounded-xl border border-zinc-700 bg-zinc-950 px-4 py-3 text-sm outline-none focus:border-cyan-500"
            />
          </div>

          <button
            type="submit"
            disabled={runningAgent || !agentInput.trim()}
            className="rounded-lg bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
          >
            {runningAgent ? "Exécution..." : "Exécuter"}
          </button>
        </form>

        {agentResult && (
          <pre className="mt-4 max-h-80 overflow-auto rounded-xl border border-zinc-800 bg-zinc-950 p-4 text-xs text-zinc-200">
            {JSON.stringify(agentResult, null, 2)}
          </pre>
        )}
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