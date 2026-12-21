import { useEffect, useState } from "react";

import {
  approveAction,
  executeTool,
  getPendingActions,
  getTools,
  getToolsConfig,
  rejectAction,
  requestAction,
  type PendingAction,
  type ToolInfo,
  type ToolPermission,
  type ToolsConfig,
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

function formatDate(value: string | null) {
  if (!value) return "Date inconnue";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("fr-FR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

export default function Tools() {
  const [tools, setTools] = useState<ToolInfo[]>([]);
  const [config, setConfig] = useState<ToolsConfig | null>(null);
  const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [runningTool, setRunningTool] = useState<string | null>(null);
  const [decidingId, setDecidingId] = useState<number | null>(null);
  const [inputs, setInputs] = useState<Record<string, Record<string, string>>>({});
  const [results, setResults] = useState<Record<string, Record<string, unknown>>>({});

  async function loadAll() {
    setLoading(true);
    setError("");

    try {
      const data = await getTools();
      setTools(data.details);

      const [configResult, pendingResult] = await Promise.allSettled([
        getToolsConfig(),
        getPendingActions("pending"),
      ]);

      if (configResult.status === "fulfilled") {
        setConfig(configResult.value);
      }
      if (pendingResult.status === "fulfilled") {
        setPendingActions(pendingResult.value.actions);
      }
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
    void loadAll();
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

  function parseArguments(tool: ToolInfo): Record<string, unknown> {
    const properties = tool.parameters.properties ?? {};
    const rawArgs = inputs[tool.name] ?? {};
    const args: Record<string, unknown> = {};

    for (const [key, schema] of Object.entries(properties)) {
      const value = rawArgs[key];
      if (value === undefined || value === "") continue;

      if (schema.type === "integer") {
        args[key] = Number.parseInt(value, 10);
      } else if (schema.type === "boolean") {
        args[key] = value === "true";
      } else if (schema.type === "array" || schema.type === "object") {
        try {
          args[key] = JSON.parse(value);
        } catch {
          throw new Error(`Le paramètre « ${key} » doit être du JSON valide.`);
        }
      } else {
        args[key] = value;
      }
    }

    return args;
  }

  async function handleRun(tool: ToolInfo) {
    setRunningTool(tool.name);
    setError("");
    setNotice("");

    try {
      const args = parseArguments(tool);

      if (tool.permission !== "read") {
        const created = await requestAction(
          tool.name,
          args,
          `Demande manuelle depuis la page Outils`
        );
        setPendingActions((prev) => [created, ...prev]);
        setNotice(
          `Action #${created.id} (${tool.name}) ajoutée en attente de validation.`
        );
        return;
      }

      const response = await executeTool(tool.name, args, false);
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

  async function handleApprove(action: PendingAction) {
    setDecidingId(action.id);
    setError("");
    setNotice("");

    try {
      const response = await approveAction(action.id);
      setPendingActions((prev) => prev.filter((item) => item.id !== action.id));
      setResults((prev) => ({
        ...prev,
        [action.tool_name]: response.result,
      }));
      setNotice(
        `Action #${action.id} (${action.tool_name}) ${
          response.action.status === "executed" ? "exécutée" : "échouée"
        }.`
      );
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Impossible d'approuver l'action #${action.id}.`
      );
    } finally {
      setDecidingId(null);
    }
  }

  async function handleReject(action: PendingAction) {
    setDecidingId(action.id);
    setError("");
    setNotice("");

    try {
      await rejectAction(action.id, "Refusée depuis l'interface");
      setPendingActions((prev) => prev.filter((item) => item.id !== action.id));
      setNotice(`Action #${action.id} (${action.tool_name}) refusée.`);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : `Impossible de refuser l'action #${action.id}.`
      );
    } finally {
      setDecidingId(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 text-white">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold text-cyan-400">
            Outils &amp; Actions ATHENA
          </h1>
          <p className="mt-1 text-zinc-400">
            Outils locaux enregistrés, validation côté serveur et sécurité
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadAll()}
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

      {notice && (
        <p className="rounded-lg border border-cyan-800 bg-cyan-950/60 p-4 text-cyan-200">
          {notice}
        </p>
      )}

      {config && (
        <section className="space-y-3 rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 text-xs text-zinc-300">
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <p className="font-semibold text-zinc-200">Dossiers autorisés</p>
              <p className="mt-1 font-mono text-zinc-400">
                {config.allowed_dirs.join(" · ") || "Aucun"}
              </p>
            </div>
            <div>
              <p className="font-semibold text-zinc-200">
                Applications autorisées
              </p>
              <p className="mt-1 font-mono text-zinc-400">
                {config.allowed_apps.join(", ") || "Aucune"}
              </p>
            </div>
            <div>
              <p className="font-semibold text-zinc-200">
                Commandes autorisées
              </p>
              <p className="mt-1 font-mono text-zinc-400">
                {(config.allowed_commands ?? []).join(", ") || "Aucune"}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2 border-t border-zinc-800 pt-3">
            <span
              className={`rounded-full border px-2.5 py-0.5 ${
                config.allow_write
                  ? "border-emerald-800 bg-emerald-950 text-emerald-300"
                  : "border-amber-800 bg-amber-950 text-amber-300"
              }`}
            >
              Écriture : {config.allow_write ? "activée" : "désactivée côté serveur"}
            </span>
            <span className="rounded-full border border-red-800 bg-red-950 px-2.5 py-0.5 text-red-300">
              Actions sensibles :{" "}
              {config.sensitive_enabled ? "activées" : "désactivées"}
            </span>
            <span
              className={`rounded-full border px-2.5 py-0.5 ${
                config.auth_enabled
                  ? "border-cyan-800 bg-cyan-950 text-cyan-300"
                  : "border-zinc-700 bg-zinc-900 text-zinc-400"
              }`}
            >
              Auth Bearer : {config.auth_enabled ? "active" : "désactivée (local)"}
            </span>
          </div>
          {config.write_activation?.requested &&
            !config.write_activation.enabled && (
              <p className="text-amber-300">
                Écriture demandée mais désactivée. Contrôles en échec :{" "}
                {Object.entries(config.write_activation.checks)
                  .filter(([, ok]) => !ok)
                  .map(([name]) => name)
                  .join(", ") || "aucun détail"}
              </p>
            )}
        </section>
      )}

      <section className="space-y-3 rounded-2xl border border-zinc-800 bg-zinc-900 p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-amber-300">
            Actions en attente de validation ({pendingActions.length})
          </h2>
        </div>

        {pendingActions.length === 0 ? (
          <p className="text-sm text-zinc-400">
            Aucune action en attente. Les actions d&apos;écriture ou sensibles
            proposées par le chat ou ce panneau apparaîtront ici.
          </p>
        ) : (
          <div className="space-y-3">
            {pendingActions.map((action) => (
              <div
                key={action.id}
                className="rounded-xl border border-amber-900/60 bg-zinc-950 p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-cyan-400">
                        #{action.id} · {action.tool_name}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${PERMISSION_STYLES[action.permission]}`}
                      >
                        {PERMISSION_LABELS[action.permission]}
                      </span>
                      <span className="text-xs text-zinc-500">
                        {formatDate(action.created_at)} · source : {action.source}
                      </span>
                    </div>
                    {action.reason && (
                      <p className="mt-1 text-sm text-zinc-300">
                        {action.reason}
                      </p>
                    )}
                  </div>

                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void handleApprove(action)}
                      disabled={decidingId === action.id}
                      className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                    >
                      Approuver et exécuter
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleReject(action)}
                      disabled={decidingId === action.id}
                      className="rounded-lg bg-red-900 px-3 py-1.5 text-xs font-semibold text-red-100 hover:bg-red-800 disabled:opacity-50"
                    >
                      Refuser
                    </button>
                  </div>
                </div>

                <pre className="mt-3 max-h-48 overflow-auto rounded-lg border border-zinc-800 bg-zinc-900 p-3 text-xs text-zinc-200">
                  {JSON.stringify(action.arguments, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        )}
      </section>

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
                        {schema.type === "boolean" ? (
                          <select
                            id={`${tool.name}-${param}`}
                            value={inputs[tool.name]?.[param] ?? ""}
                            onChange={(event) =>
                              updateArg(tool.name, param, event.target.value)
                            }
                            className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-cyan-500"
                          >
                            <option value="">(défaut)</option>
                            <option value="true">true</option>
                            <option value="false">false</option>
                          </select>
                        ) : schema.type === "array" ||
                          schema.type === "object" ? (
                          <textarea
                            id={`${tool.name}-${param}`}
                            rows={3}
                            placeholder='[{"action":"mkdir","destination":"notes"}]'
                            value={inputs[tool.name]?.[param] ?? ""}
                            onChange={(event) =>
                              updateArg(tool.name, param, event.target.value)
                            }
                            className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 font-mono text-xs outline-none focus:border-cyan-500"
                          />
                        ) : (
                          <input
                            id={`${tool.name}-${param}`}
                            type={schema.type === "integer" ? "number" : "text"}
                            value={inputs[tool.name]?.[param] ?? ""}
                            onChange={(event) =>
                              updateArg(tool.name, param, event.target.value)
                            }
                            className="w-full rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm outline-none focus:border-cyan-500"
                          />
                        )}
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
                    {runningTool === tool.name
                      ? "Envoi..."
                      : tool.permission === "read"
                        ? "Exécuter"
                        : "Proposer pour validation"}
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
