import { useState } from "react";
import { API_URL, getHealth } from "../services/api";
import type { Health } from "../services/api";

const CHECKS: { key: keyof Health; label: string }[] = [
  { key: "database", label: "Base de données (PostgreSQL)" },
  { key: "ollama", label: "Ollama" },
  { key: "qdrant", label: "Qdrant" },
];

export default function Settings() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState("");

  async function testConnection() {
    setError("");

    try {
      setHealth(await getHealth());
    } catch {
      setHealth(null);
      setError("API injoignable");
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Paramètres</h1>

      <div className="rounded-xl bg-zinc-900 p-4">
        <h2 className="font-semibold">Adresse de l'API</h2>

        <p className="mt-2 font-mono text-sm text-zinc-300">{API_URL}</p>

        <p className="mt-2 text-sm text-zinc-400">
          Modifiable avec la variable VITE_API_URL au lancement du front.
        </p>
      </div>

      <div className="rounded-xl bg-zinc-900 p-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Connexion</h2>

          <button
            onClick={testConnection}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-black"
          >
            Tester
          </button>
        </div>

        {error && <p className="mt-3 text-red-400">{error}</p>}

        {health && (
          <ul className="mt-3 space-y-1 text-sm">
            {CHECKS.map((check) => (
              <li key={check.key}>
                {check.label} :{" "}
                <span
                  className={
                    health[check.key] ? "text-green-400" : "text-red-400"
                  }
                >
                  {health[check.key] ? "En ligne" : "Hors ligne"}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
