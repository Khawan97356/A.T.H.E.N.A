import { useState } from "react";
import {
  API_URL,
  getApiToken,
  getHealth,
  setApiToken,
} from "../services/api";
import type { Health } from "../services/api";

const CHECKS: { key: keyof Health; label: string }[] = [
  { key: "database", label: "Base de données (PostgreSQL)" },
  { key: "ollama", label: "Ollama" },
  { key: "qdrant", label: "Qdrant" },
];

export default function Settings() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState("");
  const [token, setToken] = useState(() => getApiToken());
  const [tokenSaved, setTokenSaved] = useState("");

  async function testConnection() {
    setError("");

    try {
      setHealth(await getHealth());
    } catch {
      setHealth(null);
      setError("API injoignable");
    }
  }

  function handleSaveToken() {
    setApiToken(token);
    setTokenSaved(
      token.trim()
        ? "Jeton enregistré localement (envoyé via Authorization: Bearer)."
        : "Jeton supprimé."
    );
  }

  function handleClearToken() {
    setToken("");
    setApiToken("");
    setTokenSaved("Jeton supprimé.");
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

      <div className="space-y-3 rounded-xl bg-zinc-900 p-4">
        <h2 className="font-semibold">Authentification locale (optionnelle)</h2>

        <p className="text-sm text-zinc-400">
          Si <code className="font-mono text-zinc-200">ATHENA_API_TOKEN</code>{" "}
          est défini côté API, saisis-le ici pour autoriser les requêtes.
        </p>

        <input
          type="password"
          value={token}
          onChange={(event) => {
            setToken(event.target.value);
            setTokenSaved("");
          }}
          placeholder="Jeton Bearer ATHENA_API_TOKEN"
          className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-cyan-500"
        />

        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleSaveToken}
            className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-black hover:bg-cyan-400"
          >
            Enregistrer
          </button>
          <button
            type="button"
            onClick={handleClearToken}
            className="rounded-lg bg-zinc-800 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-700"
          >
            Effacer
          </button>
        </div>

        {tokenSaved && (
          <p className="text-sm text-cyan-300">{tokenSaved}</p>
        )}
      </div>

      <div className="rounded-xl bg-zinc-900 p-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold">Connexion</h2>

          <button
            type="button"
            onClick={() => void testConnection()}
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
