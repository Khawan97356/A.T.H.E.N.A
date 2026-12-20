import { useEffect, useState } from "react";

import {
  executeTool,
  getTools,
  type ToolInfo,
  type ToolPermission,
} from "../services/tools";

const PERMISSION_STYLES: Record<ToolPermission, string> = {
  read: "bg-emerald-950 text-emerald-300 border-emerald-800",
  write: "bg-amber-950 text-amber-300 border-amber-800",
  sensitive: "bg-red-950 text-red-300 border-red-800",
};

const PERMISSION_LABELS: Record<ToolPermission, string> = {
  read: "Lecture",
  write: "Écriture",
  sensitive: "Sensible",
};

export default function Tools() {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [runningTool, setRunningTool] = useState<string | null>(null);
  const [inputs, setInputs] = useState<Record<string, Record<string, string>>>({});
  const [results, setResults] = useState<Record<string, Record<string, unknown>>>({});

  async function loadTools() {
    setLoading(true);
    setError("");

    try {
      const data = await getTools();
      setTools(data.details);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de charger les outils."
      );
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadTools();
  }, []);

  function updateArg(toolName: string, param: string, value: string) {
    setInputs((prev) => ({
      ...prev,
      [toolName]: {
        ...prev[toolName],
        [param]: value,
      },
    }));
  }

  async function handleRun(tool: ToolInfo) {
    setRunningTool(tool.name);
    setError("");

    try {
      const properties = tool.parameters.properties ?? {};
      const rawArgs = inputs[tool.name] ?? {};
      const args: Record<string, unknown> = {};

      for (const [key, schema] of Object.entries(properties)) {
        const value = rawArgs[key];
        if (value === undefined || value === "") continue;

        if (schema.type === "integer") {
          args[key] = Number.parseInt(value, 10);
        } else {
          args[key] = value;
        }
      }

      let approved = false;
      if (tool.permission !== "read") {
        approved = window.confirm(
          `Autoriser l'exécution de l'outil sensible « ${tool.name} » ?`
        );
        if (!approved) {
          return;
        }
      }

      const response = await executeTool(tool.name, args, approved);
      setResults((prev) => ({
        ...prev,
        [tool.name]: response.result,
      }));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Impossible d'exécuter ${tool.name}.`
      );
    } finally {
      setRunningTool(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 text-white">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-cyan-400">
            Outils ATHENA
          </h1>
          <p className="mt-1 text-zinc-400">
            Outils locaux enregistrés et contrôle des permissions
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadTools()}
          disabled={loading}
          className="rounded-lg bg-zinc-800 px-4 py-2 text-sm hover:bg-zinc-700 disabled:opacity-50"
        >
          Actualiser
        </button>
      </header>

      {error && (
        <p role="alert" className="rounded-lg bg-red-950 p-4 text-red-300">
          {error}
        </p>
      )}

      {loading ? (
        <p className="text-zinc-400">Chargement...</p>
      ) : tools.length === 0 ? (
        <p className="text-zinc-400">Aucun outil enregistré.</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {tools.map((tool) => {
            const properties = Object.entries(tool.parameters.properties ?? {});
            const required = new Set(tool.parameters.required ?? []);
            const result = results[tool.name];

            return (
              <section
                key={tool.name}
                className="flex flex-col gap-4 rounded-2xl border border-zinc-800 bg-zinc-900 p-5"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="font-mono text-lg font-semibold text-cyan-400">
                      {tool.name}
                    </h2>
                    <p className="mt-1 text-sm text-zinc-400">
                      {tool.description || "Aucune description."}
                    </p>
                  </div>

                  <span
                    className={`rounded-full border px-2.5 py-1 text-xs font-medium ${PERMISSION_STYLES[tool.permission]}`}
                  >
                    {PERMISSION_LABELS[tool.permission]}
                  </span>
                </div>

                {properties.length > 0 && (
                  <div className="space-y-3">
                    {properties.map(([param, schema]) => (
                      <div key={param}>
                        <label
                          htmlFor={`${tool.name}-${param}`}
                          className="mb-1 block text-xs text-zinc-300"
                        >
                          {param}
                          {required.has(param) ? " *" : ""}
                          {schema.description ? ` — ${schema.description}` : ""}
                        </label>
                        <input
                          id={`${tool.name}-${param}`}
                          type={schema.type === "integer" ? "number" : "text"}
                          value={inputs[tool.name]?.[param] ?? ""}
                          onChange={(event) =>
                            updateArg(tool.name, param, event.target.value)
                          }
                          className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-cyan-500"
                        />
                      </div>
                    ))}
                  </div>
                )}

                <div>
                  <button
                    type="button"
                    onClick={() => void handleRun(tool)}
                    disabled={runningTool === tool.name}
                    className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
                  >
                    {runningTool === tool.name ? "Exécution..." : "Exécuter"}
                  </button>
                </div>

                {result && (
                  <pre className="max-h-64 overflow-auto rounded-xl border border-zinc-800 bg-zinc-950 p-3 text-xs text-zinc-200">
                    {JSON.stringify(result, null, 2)}
                  </pre>
                )}
              </section>
            );
          })}
        </div>
      )}
    </div>
  );
}
