import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  addMemory,
  deleteMemory,
  getMemories,
  searchMemories,
  searchSemanticMemories,
  updateMemory,
} from "../services/api";
import type { MemoryItem, SemanticMemoryItem } from "../services/api";

export default function Memory() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [newKey, setNewKey] = useState("");
  const [newValue, setNewValue] = useState("");
  const [query, setQuery] = useState("");
  const [activeQuery, setActiveQuery] = useState("");
  const [error, setError] = useState("");
  const [semanticQuery, setSemanticQuery] = useState("");
  const [semanticResults, setSemanticResults] = useState<
    SemanticMemoryItem[]
  >([]);
  const [semanticActiveQuery, setSemanticActiveQuery] = useState("");
  const [semanticLoading, setSemanticLoading] = useState(false);
  const [semanticError, setSemanticError] = useState("");

  useEffect(() => {
    loadMemories();
  }, []);

  async function loadMemories() {
    setError("");

    try {
      const data = await getMemories();
      setMemories(data.memories ?? []);
      setActiveQuery("");
    } catch {
      setError("API injoignable");
    } finally {
      setLoading(false);
    }
  }

  async function runSearch(term: string) {
    setError("");

    try {
      const data = await searchMemories(term);
      setMemories(data.memories ?? []);
      setActiveQuery(term);
    } catch {
      setError("Recherche impossible : API injoignable.");
    } finally {
      setLoading(false);
    }
  }

  async function refresh() {
    if (activeQuery) {
      await runSearch(activeQuery);
    } else {
      await loadMemories();
    }
  }

  async function handleSearch(event: FormEvent) {
    event.preventDefault();

    const term = query.trim();

    if (!term) {
      setQuery("");
      await loadMemories();
      return;
    }

    await runSearch(term);
  }

  function clearSearch() {
    setQuery("");
    loadMemories();
  }

  async function handleSemanticSearch(event: FormEvent) {
    event.preventDefault();

    const term = semanticQuery.trim();

    if (!term || semanticLoading) return;

    setSemanticLoading(true);
    setSemanticError("");

    try {
      const data = await searchSemanticMemories(term);
      setSemanticResults(data.memories ?? []);
      setSemanticActiveQuery(term);
    } catch (err) {
      setSemanticResults([]);
      setSemanticActiveQuery("");
      setSemanticError(
        err instanceof Error
          ? err.message
          : "Recherche sémantique impossible."
      );
    } finally {
      setSemanticLoading(false);
    }
  }

  async function handleAdd() {
    const key = newKey.trim().toLowerCase();
    const value = newValue.trim();

    if (!key || !value) {
      return;
    }

    setError("");

    try {
      await addMemory(key, value);
      setNewKey("");
      setNewValue("");
      await refresh();
    } catch {
      setError(
        "Ajout refusé : clé en minuscules (chiffres et _ autorisés) et API joignable."
      );
    }
  }

  async function handleDelete(key: string) {
    if (!window.confirm(`Supprimer "${key}" ?`)) {
      return;
    }

    await deleteMemory(key);
    await refresh();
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

    await refresh();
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

      <form
        onSubmit={handleSearch}
        className="mb-4 flex flex-wrap gap-2 rounded-xl bg-zinc-900 p-4"
      >
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Rechercher dans les souvenirs..."
          className="flex-1 rounded bg-zinc-800 px-3 py-2"
        />

        <button
          type="submit"
          className="rounded bg-cyan-500 px-4 py-2 font-semibold text-black"
        >
          Rechercher
        </button>

        {activeQuery && (
          <button
            type="button"
            onClick={clearSearch}
            className="rounded bg-zinc-700 px-4 py-2"
          >
            Tout afficher
          </button>
        )}
      </form>

      <div className="mb-6 flex flex-wrap gap-2 rounded-xl bg-zinc-900 p-4">
        <input
          value={newKey}
          onChange={(e) => setNewKey(e.target.value)}
          placeholder="clé (ex. user_name)"
          className="rounded bg-zinc-800 px-3 py-2"
        />

        <input
          value={newValue}
          onChange={(e) => setNewValue(e.target.value)}
          placeholder="valeur"
          className="flex-1 rounded bg-zinc-800 px-3 py-2"
        />

        <button
          onClick={handleAdd}
          className="rounded bg-cyan-500 px-4 py-2 font-semibold text-black"
        >
          Ajouter
        </button>
      </div>

      {error && <p className="mb-4 text-red-400">{error}</p>}

      <section className="mb-6 rounded-xl bg-zinc-900 p-4">
        <h2 className="mb-1 text-lg font-semibold text-cyan-400">
          Recherche sémantique (Qdrant)
        </h2>

        <p className="mb-3 text-sm text-zinc-400">
          Affiche les souvenirs proches d'une question, par le sens.
        </p>

        <form onSubmit={handleSemanticSearch} className="flex flex-wrap gap-2">
          <input
            value={semanticQuery}
            onChange={(e) => setSemanticQuery(e.target.value)}
            placeholder="Poser une question (ex. mes projets...)"
            maxLength={500}
            aria-label="Question pour la recherche sémantique"
            className="flex-1 rounded bg-zinc-800 px-3 py-2"
          />

          <button
            type="submit"
            disabled={semanticLoading || !semanticQuery.trim()}
            className="rounded bg-cyan-500 px-4 py-2 font-semibold text-black disabled:opacity-50"
          >
            {semanticLoading ? "Recherche..." : "Rechercher"}
          </button>
        </form>

        {semanticError && (
          <p role="alert" className="mt-3 text-sm text-red-400">
            {semanticError}
          </p>
        )}

        {semanticActiveQuery && !semanticError && (
          <div className="mt-3 space-y-2">
            <p className="text-sm text-zinc-400">
              {semanticResults.length} souvenir
              {semanticResults.length > 1 ? "s" : ""} proche
              {semanticResults.length > 1 ? "s" : ""} de «{" "}
              {semanticActiveQuery} »
            </p>

            {semanticResults.length === 0 ? (
              <p className="text-zinc-500">
                Aucun souvenir sémantique pour le moment.
              </p>
            ) : (
              semanticResults.map((item, index) => (
                <div
                  key={`${index}-${item.text}`}
                  className="rounded-xl border border-zinc-800 bg-zinc-950 p-3"
                >
                  <p className="whitespace-pre-wrap text-sm text-zinc-200">
                    {item.text}
                  </p>

                  {typeof item.score === "number" && (
                    <p className="mt-1 text-xs text-cyan-400">
                      Proximité : {Math.round(item.score * 100)}%
                    </p>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </section>

      {activeQuery && (
        <p className="mb-4 text-sm text-zinc-400">
          {memories.length} résultat{memories.length > 1 ? "s" : ""} pour «{" "}
          {activeQuery} »
        </p>
      )}

      {loading && <p>Chargement...</p>}

      {!loading && memories.length === 0 && (
        <p className="text-zinc-400">
          {activeQuery
            ? "Aucun souvenir ne correspond à la recherche."
            : "Aucun souvenir enregistré."}
        </p>
      )}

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
