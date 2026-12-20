import { Outlet, Link, NavLink } from "react-router-dom";


export default function MainLayout() {
  return (
    <div className="flex h-screen bg-zinc-950 text-white">
      <aside className="w-64 border-r border-zinc-800 p-4">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-cyan-400">
            ATHENA
          </h1>

          <p className="text-xs text-zinc-500">
            AI Operating System
          </p>
        </div>

        <nav className="flex flex-col gap-3">
          <Link to="/">Dashboard</Link>
          <Link to="/chat">Chat</Link>
          <Link to="/history">Historique</Link>
          <Link to="/memory">Memory</Link>
          <Link to="/agents">Agents</Link>
          <Link to="/settings">Paramètres</Link>
        </nav>
      </aside>

      <main className="flex-1 overflow-y-auto p-6">
        <Outlet />
      </main>

      <NavLink
        to="/agents"
        className="rounded-lg p-3 hover:bg-zinc-90"
      >
        Agents
      </NavLink>
    </div>
  );
}
