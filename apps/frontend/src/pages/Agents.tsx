import { useEffect, useState } from "react";
import { getAgents } from "../services/api";
import type { AgentInfo } from "../services/api";

export default function Agents() {
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadAgents();
  }, []);

  async function loadAgents() {
    setError("");

    try {
      const data = await getAgents();
      setAgents(data.agents ?? []);
    } catch {
      setError("API injoignable. Lance uvicorn app.main:app depuis services/api.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-3xl font-bold">
          Agents ATHENA
        </h1>

        <button
          onClick={loadAgents}
          className="rounded-lg bg-cyan-500 px-4 py-2 text-black"
        >
          Actualiser
        </button>
      </div>

      {loading && <p>Chargement...</p>}

      {error && <p className="text-red-400">{error}</p>}

      <div className="grid gap-4">
        {agents.map((agent) => (
          <div
            key={agent.name}
            className="rounded-xl bg-zinc-900 p-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-cyan-400">
                {agent.name}
              </h2>

              <span className="text-sm text-green-400">
                {agent.status}
              </span>
            </div>

            <p className="mt-2 text-zinc-300">
              {agent.description}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
