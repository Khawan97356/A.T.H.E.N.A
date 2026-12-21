import { useState } from "react";
import { streamMessage } from "../services/api";

type ToolCallNotice = {
  tool: string;
  result: Record<string, unknown>;
};

export default function Chat() {
  const [message, setMessage] = useState("");
  const [response, setResponse] = useState("");
  const [toolCalls, setToolCalls] = useState<ToolCallNotice[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSend = async () => {
    const trimmed = message.trim();
    if (!trimmed || loading) return;

    setLoading(true);
    setError("");
    setResponse("");
    setToolCalls([]);

    try {
      await streamMessage(trimmed, (event) => {
        if (event.type === "delta") {
          setResponse((prev) => prev + event.content);
        } else if (event.type === "tool") {
          setToolCalls((prev) => [
            ...prev,
            { tool: event.tool, result: event.result },
          ]);
        } else if (event.type === "done") {
          setResponse(event.response);
        }
      });
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de contacter ATHENA."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl space-y-4">
      <h1 className="text-3xl font-bold">Chat ATHENA</h1>

      <textarea
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        placeholder="Parle à ATHENA..."
        rows={4}
        className="w-full rounded-lg border border-zinc-800 bg-zinc-900 p-4 outline-none focus:border-cyan-500"
      />

      <button
        type="button"
        onClick={() => void handleSend()}
        disabled={loading || !message.trim()}
        className="rounded-lg bg-cyan-500 px-4 py-2 font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
      >
        {loading ? "Réponse en cours..." : "Envoyer"}
      </button>

      {error && (
        <p role="alert" className="rounded-lg bg-red-950 p-3 text-sm text-red-300">
          {error}
        </p>
      )}

      {toolCalls.length > 0 && (
        <div className="space-y-2 rounded-lg border border-zinc-800 bg-zinc-900/70 p-3 text-xs">
          <p className="font-semibold text-cyan-400">Outils sollicités</p>
          {toolCalls.map((call, index) => (
            <div key={`${call.tool}-${index}`} className="text-zinc-300">
              <span className="font-mono">{call.tool}</span>
              {call.result.pending_approval === true
                ? ` — en attente de validation (#${String(call.result.action_id ?? "")})`
                : call.result.success === true
                  ? " — exécuté"
                  : " — échec"}
            </div>
          ))}
        </div>
      )}

      {response && (
        <div className="whitespace-pre-wrap rounded-lg bg-zinc-900 p-4">
          {response}
        </div>
      )}
    </div>
  );
}
