import { useEffect, useState } from "react";
import { getConversations, getSessions } from "../services/api";
import type { ConversationItem, SessionItem } from "../services/api";
import {
  getActionLogs,
  type ActionLogEntry,
  type ActionLogStatus,
} from "../services/tools";

const STATUS_STYLES: Record<ActionLogEntry["status"], string> = {
  executed: "bg-emerald-950 text-emerald-300 border-emerald-800",
  pending: "bg-amber-950 text-amber-300 border-amber-800",
  denied: "bg-red-950 text-red-300 border-red-800",
  rejected: "bg-orange-950 text-orange-300 border-orange-800",
  failed: "bg-red-950 text-red-300 border-red-800",
};

const STATUS_LABELS: Record<ActionLogEntry["status"], string> = {
  executed: "Exécutée",
  pending: "En attente",
  denied: "Refusée (permission)",
  rejected: "Refusée",
  failed: "Échouée",
};

function formatDate(value: string | null) {
  if (!value) return "Date inconnue";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString("fr-FR", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function History() {
  const [tab, setTab] = useState<"sessions" | "conversations" | "actions">(
    "sessions"
  );
  const [statusFilter, setStatusFilter] = useState<ActionLogStatus | "">("");
  const [sessions, setSessions] = useState<SessionItem[]>([]);
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [logs, setLogs] = useState<ActionLogEntry[]>([]);
  const [logsError, setLogsError] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    void loadAll(statusFilter);
  }, [statusFilter]);

  async function loadAll(filter: ActionLogStatus | "" = statusFilter) {
    setError("");
    setLogsError("");
    setLoading(true);

    try {
      const [sessionsResult, convResult, logsResult] = await Promise.allSettled([
        getSessions(),
        getConversations(),
        getActionLogs(50, filter || undefined),
      ]);

      if (sessionsResult.status === "fulfilled") {
        setSessions(sessionsResult.value.sessions ?? []);
      } else {
        setSessions([]);
      }

      if (convResult.status === "fulfilled") {
        setConversations(convResult.value.conversations ?? []);
      } else {
        setError(
          convResult.reason instanceof Error
            ? convResult.reason.message
            : "API injoignable. Lance uvicorn app.main:app depuis services/api."
        );
      }

      if (logsResult.status === "fulfilled") {
        setLogs(logsResult.value.logs ?? []);
      } else {
        setLogs([]);
        setLogsError(
          logsResult.reason instanceof Error
            ? logsResult.reason.message
            : "Impossible de charger le journal d'actions."
        );
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-bold">Historique</h1>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setTab("sessions")}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              tab === "sessions"
                ? "bg-cyan-500 text-black"
                : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
            }`}
          >
            Sessions ({sessions.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("conversations")}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              tab === "conversations"
                ? "bg-cyan-500 text-black"
                : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
            }`}
          >
            Conversations ({conversations.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("actions")}
            className={`rounded-lg px-4 py-2 text-sm font-medium ${
              tab === "actions"
                ? "bg-cyan-500 text-black"
                : "bg-zinc-800 text-zinc-300 hover:bg-zinc-700"
            }`}
          >
            Journal d&apos;actions ({logs.length})
          </button>
          <button
            type="button"
            onClick={() => void loadAll()}
            className="rounded-lg bg-zinc-800 px-4 py-2 text-sm text-white hover:bg-zinc-700"
          >
            Actualiser
          </button>
        </div>
      </div>

      {loading && <p>Chargement...</p>}

      {error && <p className="text-red-400">{error}</p>}

      {!loading && !error && tab === "sessions" && (
        <>
          {sessions.length === 0 ? (
            <p className="text-zinc-400">
              Aucune session enregistrée. Les messages du Chat sont rattachés à
              la session en cours ; « Terminer la session » enregistre le résumé.
            </p>
          ) : (
            <div className="grid gap-4">
              {sessions.map((session) => (
                <div
                  key={session.session_id}
                  className="rounded-xl bg-zinc-900 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-semibold text-cyan-400">
                      {session.title || "Session sans titre"}
                    </p>
                    <p className="text-xs text-zinc-500">
                      {formatDate(session.started_at)} · {session.message_count}{" "}
                      échange{session.message_count > 1 ? "s" : ""} ·{" "}
                      {session.ended_at ? "terminée" : "en cours"}
                    </p>
                  </div>

                  {session.summary ? (
                    <p className="mt-2 whitespace-pre-wrap text-sm text-zinc-200">
                      {session.summary}
                    </p>
                  ) : (
                    <p className="mt-2 text-sm text-zinc-500">
                      Pas encore de résumé (session non terminée).
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {!loading && !error && tab === "conversations" && (
        <>
          {conversations.length === 0 ? (
            <p className="text-zinc-400">
              Aucun échange enregistré. Pose une question dans le Chat.
            </p>
          ) : (
            <div className="grid gap-4">
              {conversations.map((conversation, index) => (
                <div
                  key={`${conversation.created_at ?? "sans-date"}-${index}`}
                  className="rounded-xl bg-zinc-900 p-4"
                >
                  <p className="text-xs text-zinc-500">
                    {formatDate(conversation.created_at)}
                  </p>

                  <p className="mt-2 font-semibold text-cyan-400">
                    {conversation.message}
                  </p>

                  <p className="mt-2 whitespace-pre-wrap text-zinc-200">
                    {conversation.response}
                  </p>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {!loading && tab === "actions" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="action-status-filter" className="text-sm text-zinc-400">
              Statut :
            </label>
            <select
              id="action-status-filter"
              value={statusFilter}
              onChange={(event) =>
                setStatusFilter(event.target.value as ActionLogStatus | "")
              }
              className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-sm outline-none focus:border-cyan-500"
            >
              <option value="">Tous</option>
              <option value="executed">Exécutée</option>
              <option value="pending">En attente</option>
              <option value="denied">Refusée (permission)</option>
              <option value="rejected">Refusée</option>
              <option value="failed">Échouée</option>
            </select>
          </div>

          {logsError && (
            <p role="alert" className="rounded-lg bg-red-950 p-3 text-sm text-red-300">
              {logsError}
            </p>
          )}

          {!logsError && logs.length === 0 ? (
            <p className="text-zinc-400">
              Aucune action enregistrée pour le moment.
            </p>
          ) : (
            <div className="grid gap-3">
              {logs.map((entry) => (
                <div
                  key={entry.id}
                  className="rounded-xl border border-zinc-800 bg-zinc-900 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-cyan-400">
                        {entry.tool_name}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[entry.status]}`}
                      >
                        {STATUS_LABELS[entry.status]}
                      </span>
                      <span className="text-xs text-zinc-500">
                        {entry.permission} · source : {entry.source}
                        {entry.pending_action_id
                          ? ` · action #${entry.pending_action_id}`
                          : ""}
                      </span>
                    </div>
                    <p className="text-xs text-zinc-500">
                      {formatDate(entry.created_at)}
                    </p>
                  </div>

                  {entry.error && (
                    <p className="mt-2 text-xs text-red-300">{entry.error}</p>
                  )}

                  <pre className="mt-2 max-h-40 overflow-auto rounded-lg border border-zinc-800 bg-zinc-950 p-2 text-xs text-zinc-300">
                    {JSON.stringify(entry.arguments, null, 2)}
                  </pre>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
