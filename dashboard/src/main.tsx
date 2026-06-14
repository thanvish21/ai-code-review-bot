import React from "react";
import ReactDOM from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import App from "./App";
import "./styles.css";
import { Analytics } from "./pages/Analytics";
import { Repos } from "./pages/Repos";
import { RepoConfigPage } from "./pages/RepoConfig";
import { ReviewDetailPage } from "./pages/ReviewDetail";
import { Reviews } from "./pages/Reviews";
import { WebhookLogs } from "./pages/WebhookLogs";

const router = createBrowserRouter([
  {
    path: "/",
    element: <App />,
    children: [
      { index: true, element: <Analytics /> },
      { path: "repos", element: <Repos /> },
      { path: "repos/:repoId/config", element: <RepoConfigPage /> },
      { path: "reviews", element: <Reviews /> },
      { path: "reviews/:reviewId", element: <ReviewDetailPage /> },
      { path: "webhooks", element: <WebhookLogs /> },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <RouterProvider router={router} />
  </React.StrictMode>,
);
