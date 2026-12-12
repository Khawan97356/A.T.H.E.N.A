import { useState } from "react";
import { sendMessage } from "../services/api";

export default function Chat() {
  const [message, setMessage] = useState("");
  const [response, setResponse] = useState("");

  const handleSend = async () => {
    if (!message.trim()) return;

    const data = await sendMessage(message);

    setResponse(data.response);
  };

  return (
    <div className="space-y-4 max-w-4xl">
      <h1 className="text-3xl font-bold">
        Chat ATHENA
      </h1>

      <textarea
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        placeholder="Parle à ATHENA..."
        className="w-full rounded-lg bg-zinc-900 p-4"
      />

      <button
        onClick={handleSend}
        className="rounded-lg bg-cyan-500 px-4 py-2 font-semibold text-black"
      >
        Envoyer
      </button>

      {response && (
        <div className="rounded-lg bg-zinc-900 p-4 whitespace-pre-wrap">
          {response}
        </div>
      )}
    </div>
  );
}
