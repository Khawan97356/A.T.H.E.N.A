import { useEffect, useState } from "react";
import {
  getMemories,
  deleteMemory,
  updateMemory,
} from "../services/api";

type MemoryItem = {
  key: string;
  value: string;
};

export default function Memory() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadMemories();
  }, []);

  async function loadMemories() {
    try {
      const data = await getMemories();
      setMemories(data.memories ?? []);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(key: string) {
    if (!window.confirm(`Supprimer "${key}" ?`)) {
      return;
    }

    await deleteMemory(key);
    await loadMemories();
  }

  async function handleEdit(
    key: string,
    currentValue: string
  ) {
    const newValue = window.prompt(
      `Modifier ${key}`,
      currentValue
    );

    if (!newValue || newValue === currentValue) {
      return;
    }

    await updateMemory(
      key,
      newValue
    );

    await loadMemories();
  }

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-3xl font-bold">
          Mémoire ATHENA
        </h1>

        <button
          onClick={loadMemories}
          className="rounded-lg bg-cyan-500 px-4 py-2 text-black"
        >
          Actualiser
        </button>
      </div>

      {loading && <p>Chargement...</p>}

      <div className="grid gap-4">
        {memories.map((memory) => (
          <div
            key={memory.key}
            className="rounded-xl bg-zinc-900 p-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-cyan-400">
                {memory.key}
              </h2>

              <div className="flex gap-2">
                <button
                  onClick={() =>
                    handleEdit(
                      memory.key,
                      memory.value
                    )
                  }
                  className="rounded bg-blue-500 px-3 py-1 text-sm text-white"
                >
                  Modifier
                </button>

                <button
                  onClick={() =>
                    handleDelete(memory.key)
                  }
                  className="rounded bg-red-500 px-3 py-1 text-sm text-white"
                >
                  Supprimer
                </button>
              </div>
            </div>

            <p className="mt-2">
              {memory.value}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}