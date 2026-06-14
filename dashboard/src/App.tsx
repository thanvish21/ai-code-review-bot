import { NavLink, Outlet } from "react-router-dom";

const links = [
  { to: "/", label: "Overview", end: true },
  { to: "/repos", label: "Repositories" },
  { to: "/reviews", label: "Reviews" },
  { to: "/webhooks", label: "Webhook Logs" },
];

export default function App() {
  return (
    <div className="layout">
      <aside className="sidebar">
        <h1 className="logo">🤖 AI Review</h1>
        <nav>
          {links.map((l) => (
            <NavLink
              key={l.to}
              to={l.to}
              end={l.end}
              className={({ isActive }) => (isActive ? "active" : "")}
            >
              {l.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
