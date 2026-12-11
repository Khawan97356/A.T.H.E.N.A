import { useState } from "react";
import { sendMessage } from "../services/api";

export default function Chat() {
  const [response, setResponse] = useState("");

  const handleSend = async () => {
    const data = await sendMessage();
    setResponse(data.response);
  };

  return (
    <div className="space-y-4">
      <h1 className="text-3xl font-bold">
        Chat ATHENA
      </h1>

      <button
        onClick={handleSend}
        className="rounded-lg bg-cyan-500 px-4 py-2 text-black font-semibold"
      >
        Envoyer un message
      </button>

      {response && (
        <div className="rounded-lg bg-zinc-900 p-4">
          {response}
        </div>
      )}
    </div>
  );
}
