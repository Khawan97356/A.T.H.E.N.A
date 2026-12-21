import { createBrowserRouter } from "react-router-dom";

import MainLayout from "../layouts/MainLayout";

import Dashboard from "../pages/Dashboard";
import Chat from "../pages/Chat";
import History from "../pages/History";
import Memory from "../pages/Memory";
import Agents from "../pages/Agents";
import Plans from "../pages/Plans";
import Tools from "../pages/Tools";
import Settings from "../pages/Settings";

export const router = createBrowserRouter([
  {
    path: "/",
    element: <MainLayout />,
    children: [
      {
        index: true,
        element: <Dashboard />,
      },
      {
        path: "chat",
        element: <Chat />,
      },
      {
        path: "history",
        element: <History />,
      },
      {
        path: "memory",
        element: <Memory />,
      },
      {
        path: "agents",
        element: <Agents />,
      },
      {
        path: "plans",
        element: <Plans />,
      },
      {
        path: "tools",
        element: <Tools />,
      },
      {
        path: "settings",
        element: <Settings />,
      },
    ],
  },
]);
