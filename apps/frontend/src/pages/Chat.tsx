import { useEffect, useRef, useState } from "react";
import {
  endSession,
  getVoiceStatus,
  speakText,
  streamMessage,
  transcribeAudio,
  type VoiceStatus,
} from "../services/api";

type ToolCallNotice = {
  tool: string;
  result: Record<string, unknown>;
};

function newSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `session-${Date.now()}-${Math.floor(Math.random() * 1e9)}`;
}

export default function Chat() {
  const [message, setMessage] = useState("");
  const [response, setResponse] = useState("");
  const [toolCalls, setToolCalls] = useState<ToolCallNotice[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [sessionId, setSessionId] = useState(() => newSessionId());
  const [exchangeCount, setExchangeCount] = useState(0);
  const [sessionSummary, setSessionSummary] = useState("");
  const [voiceStatus, setVoiceStatus] = useState<VoiceStatus | null>(null);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [speakReply, setSpeakReply] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    let cancelled = false;

    getVoiceStatus()
      .then((status) => {
        if (cancelled) return;
        setVoiceStatus(status);
        setSpeakReply(status.enabled && status.synthesis.available);
      })
      .catch(() => {
        if (!cancelled) setVoiceStatus(null);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  async function playSpeech(text: string) {
    try {
      const blob = await speakText(text);
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } catch (err) {
      setVoiceError(
        err instanceof Error ? err.message : "Lecture vocale impossible."
      );
    }
  }

  async function transcribeRecording(blob: Blob, filename: string) {
    setTranscribing(true);
    setVoiceError("");

    try {
      const result = await transcribeAudio(blob, filename);
      const text = result.text.trim();

      if (text) {
        setMessage((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text));
      } else {
        setVoiceError("Aucune parole reconnue.");
      }
    } catch (err) {
      setVoiceError(
        err instanceof Error ? err.message : "Transcription impossible."
      );
    } finally {
      setTranscribing(false);
    }
  }

  async function handleToggleRecording() {
    if (recording) {
      recorderRef.current?.stop();
      return;
    }

    if (transcribing) return;

    if (!voiceStatus?.recognition.available) {
      setVoiceError("Reconnaissance vocale indisponible sur ce serveur.");
      return;
    }

    if (
      typeof navigator === "undefined" ||
      !navigator.mediaDevices?.getUserMedia
    ) {
      setVoiceError("Micro indisponible dans ce navigateur.");
      return;
    }

    setVoiceError("");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };

      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        const type = recorder.mimeType || "audio/webm";
        const blob = new Blob(chunksRef.current, { type });
        chunksRef.current = [];
        setRecording(false);

        const ext = type.includes("ogg")
          ? "ogg"
          : type.includes("mp4")
            ? "m4a"
            : type.includes("wav")
              ? "wav"
              : "webm";
        void transcribeRecording(blob, `voix.${ext}`);
      };

      recorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setVoiceError("Accès au micro refusé ou impossible.");
      setRecording(false);
    }
  }

  const handleSend = async () => {
    const trimmed = message.trim();
    if (!trimmed || loading) return;

    setLoading(true);
    setError("");
    setResponse("");
    setToolCalls([]);
    setSessionSummary("");

    try {
      const fullResponse = await streamMessage(
        trimmed,
        (event) => {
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
        },
        sessionId
      );
      setExchangeCount((prev) => prev + 1);

      if (speakReply && voiceStatus?.synthesis.available && fullResponse.trim()) {
        void playSpeech(fullResponse);
      }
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

  const handleEndSession = async () => {
    if (loading || exchangeCount === 0) return;

    setLoading(true);
    setError("");

    try {
      const ended = await endSession(sessionId);
      setSessionSummary(ended.summary);
      setSessionId(newSessionId());
      setExchangeCount(0);
      setResponse("");
      setToolCalls([]);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Impossible de terminer la session."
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

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => void handleSend()}
          disabled={loading || !message.trim()}
          className="rounded-lg bg-cyan-500 px-4 py-2 font-semibold text-black hover:bg-cyan-400 disabled:opacity-50"
        >
          {loading ? "Réponse en cours..." : "Envoyer"}
        </button>

        <button
          type="button"
          onClick={() => void handleEndSession()}
          disabled={loading || exchangeCount === 0}
          className="rounded-lg bg-zinc-800 px-4 py-2 text-sm text-zinc-200 hover:bg-zinc-700 disabled:opacity-50"
          title="Enregistre le résumé de cette conversation et démarre une nouvelle session"
        >
          Terminer la session
        </button>

        <span className="text-xs text-zinc-500">
          Session en cours : {exchangeCount} échange{exchangeCount > 1 ? "s" : ""}
        </span>
      </div>

      {voiceStatus?.enabled && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border border-zinc-800 bg-zinc-900/70 p-3 text-sm">
          {voiceStatus.recognition.available && (
            <button
              type="button"
              onClick={() => void handleToggleRecording()}
              disabled={transcribing}
              className={
                recording
                  ? "rounded-lg bg-red-600 px-4 py-2 font-semibold text-white hover:bg-red-500 disabled:opacity-50"
                  : "rounded-lg bg-zinc-800 px-4 py-2 text-zinc-200 hover:bg-zinc-700 disabled:opacity-50"
              }
            >
              {recording
                ? "Arrêter la dictée"
                : transcribing
                  ? "Transcription..."
                  : "Parler"}
            </button>
          )}

          {voiceStatus.synthesis.available && (
            <label className="flex items-center gap-2 text-zinc-300">
              <input
                type="checkbox"
                checked={speakReply}
                onChange={(event) => setSpeakReply(event.target.checked)}
                className="h-4 w-4 accent-cyan-500"
              />
              Lire la réponse à voix haute
            </label>
          )}

          {!voiceStatus.recognition.available &&
            !voiceStatus.synthesis.available && (
              <span className="text-zinc-400">
                Moteurs vocaux locaux non installés.
              </span>
            )}
        </div>
      )}

      {voiceError && (
        <p role="alert" className="text-sm text-amber-300">
          {voiceError}
        </p>
      )}

      {sessionSummary && (
        <div className="rounded-lg border border-cyan-800 bg-cyan-950/40 p-3 text-sm">
          <p className="font-semibold text-cyan-400">
            Session terminée — résumé enregistré
          </p>
          <p className="mt-1 whitespace-pre-wrap text-zinc-200">
            {sessionSummary}
          </p>
        </div>
      )}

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
