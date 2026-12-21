import { useEffect, useState } from "react";
import { getHealth } from "../services/api";
import type { Health } from "../services/api";

type Status = {
  label: string;
  value: boolean | null;
};

export default function Dashboard() {
  const [health, setHealth] = useState<Health | null>(null);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    getHealth()
      .then((data) => {
        setHealth(data);
        setApiOnline(true);
      })
      .catch(() => setApiOnline(false));
  }, []);

  const statuses: Status[] = [
    { label: "API", value: apiOnline },
    { label: "Base de données", value: health?.database ?? null },
    { label: "Ollama", value: health?.ollama ?? null },
    { label: "Qdrant", value: health?.qdrant ?? null },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-4xl font-bold text-cyan-400">
          ATHENA
        </h1>

        <p className="text-zinc-400">
          Système d'intelligence personnelle autonome
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {statuses.map((status) => (
          <div key={status.label} className="rounded-xl bg-zinc-900 p-4">
            <h2 className="font-semibold">{status.label}</h2>

            <p
              className={
                status.value === null
                  ? "mt-2 text-zinc-500"
                  : status.value
                    ? "mt-2 text-green-400"
                    : "mt-2 text-red-400"
              }
            >
              {status.value === null
                ? "Inconnu"
                : status.value
                  ? "En ligne"
                  : "Hors ligne"}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
