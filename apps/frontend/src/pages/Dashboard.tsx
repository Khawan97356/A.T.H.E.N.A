export default function Dashboard() {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-4xl font-bold text-cyan-400">
          ATHENA
        </h1>

        <p className="text-zinc-400">
          Système d'intelligence personnelle autonome
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">

        <div className="rounded-xl bg-zinc-900 p-4">
          <h2 className="font-semibold">Cerveau IA</h2>
          <p className="mt-2 text-red-400">
            Hors ligne
          </p>
        </div>

        <div className="rounded-xl bg-zinc-900 p-4">
          <h2 className="font-semibold">Mémoire</h2>
          <p className="mt-2 text-red-400">
            Non connectée
          </p>
        </div>

        <div className="rounded-xl bg-zinc-900 p-4">
          <h2 className="font-semibold">Ollama</h2>
          <p className="mt-2 text-red-400">
            Déconnecté
          </p>
        </div>

        <div className="rounded-xl bg-zinc-900 p-4">
          <h2 className="font-semibold">Base de données</h2>
          <p className="mt-2 text-red-400">
            Déconnectée
          </p>
        </div>

      </div>
    </div>
  );
}