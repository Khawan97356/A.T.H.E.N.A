export default function Agents() {
  const agents = [
    {
      name: "Memory Agent",
      description:
        "Gère PostgreSQL et Qdrant",
      status: "🟢",
    },
    {
      name: "Search Agent",
      description:
        "Recherche web et documentation",
      status: "🟢",
    },
    {
      name: "Planner Agent",
      description:
        "Planification et objectifs",
      status: "🟢",
    },
  ];

  return (
    <div>
      <h1 className="mb-6 text-3xl font-bold">
        Agents ATHENA
      </h1>

      <div className="grid gap-4">
        {agents.map((agent) => (
          <div
            key={agent.name}
            className="rounded-xl bg-zinc-900 p-4"
          >
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-cyan-400">
                {agent.name}
              </h2>

              <span>
                {agent.status}
              </span>
            </div>

            <p className="mt-2 text-zinc-300">
              {agent.description}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}