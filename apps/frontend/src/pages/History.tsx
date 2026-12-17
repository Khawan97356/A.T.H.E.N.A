import { useEffect, useState } from "react";
import { getConversations } from "../services/api";
import type { ConversationItem } from "../services/api";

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
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    loadConversations();
  }, []);

  async function loadConversations() {
    setError("");
    setLoading(true);

    try {
      const data = await getConversations();
      setConversations(data.conversations ?? []);
    } catch {
      setError("API injoignable. Lance uvicorn app.main:app depuis services/api.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-3xl font-bold">Historique</h1>

        <button
          onClick={loadConversations}
          className="rounded-lg bg-cyan-500 px-4 py-2 text-black"
        >
          Actualiser
        </button>
      </div>

      {loading && <p>Chargement...</p>}

      {error && <p className="text-red-400">{error}</p>}

      {!loading && !error && conversations.length === 0 && (
        <p className="text-zinc-400">
          Aucun échange enregistré. Pose une question dans le Chat.
        </p>
      )}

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
    </div>
  );
}
