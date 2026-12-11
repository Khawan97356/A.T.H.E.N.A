import { createBrowserRouter } from "react-router-dom";

import MainLayout from "../layouts/MainLayout";

import Dashboard from "../pages/Dashboard";
import Chat from "../pages/Chat";
import Memory from "../pages/Memory";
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
        path: "memory",
        element: <Memory />,
      },
      {
        path: "settings",
        element: <Settings />,
      },
    ],
  },
]);