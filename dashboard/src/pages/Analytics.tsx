import { api } from "../api";
import { useAsync } from "../hooks";

function Stat({ value, label }: { value: string | number; label: string }) {
  return (
    <div className="card">
      <div className="value">{value}</div>
      <div className="label">{label}</div>
    </div>
  );
}

function BarList({ data }: { data: Record<string, number> }) {
  const entries = Object.entries(data);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  if (entries.length === 0) return <p className="muted">No data yet.</p>;
  return (
    <div>
      {entries.map(([key, val]) => (
        <div key={key} style={{ marginBottom: 8 }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13 }}>
            <span>{key}</span>
            <span className="muted">{val}</span>
          </div>
          <div style={{ background: "#21262d", borderRadius: 4, height: 8 }}>
            <div
              style={{
                width: `${(val / max) * 100}%`,
                background: "var(--accent)",
                height: 8,
                borderRadius: 4,
              }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export function Analytics() {
  const { data, error, loading } = useAsync(() => api.analytics());

  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!data) return null;

  const minutes = data.estimated_minutes_saved;
  const timeSaved =
    minutes >= 60 ? `${(minutes / 60).toFixed(1)} h` : `${minutes} min`;

  return (
    <div>
      <h2>Overview</h2>
      <div className="cards">
        <Stat value={data.total_reviews} label="Reviews completed" />
        <Stat value={data.total_issues} label="Issues found" />
        <Stat value={data.bugs_caught} label="Bugs caught" />
        <Stat value={timeSaved} label="Est. time saved" />
        <Stat value={`${data.avg_review_seconds}s`} label="Avg review time" />
      </div>

      <div className="cards" style={{ gridTemplateColumns: "1fr 1fr 1fr" }}>
        <div className="card">
          <h3>By severity</h3>
          <BarList data={data.issues_by_severity} />
        </div>
        <div className="card">
          <h3>By category</h3>
          <BarList data={data.issues_by_category} />
        </div>
        <div className="card">
          <h3>By language</h3>
          <BarList data={data.issues_by_language} />
        </div>
      </div>
    </div>
  );
}
