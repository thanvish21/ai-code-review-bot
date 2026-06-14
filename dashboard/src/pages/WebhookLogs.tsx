import { api } from "../api";
import { useAsync } from "../hooks";

export function WebhookLogs() {
  const { data, error, loading } = useAsync(() => api.webhookLogs());

  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;

  return (
    <div>
      <h2>Webhook delivery logs</h2>
      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Event</th>
            <th>Action</th>
            <th>Repo</th>
            <th>Signature</th>
            <th>Processed</th>
            <th>Detail</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((log) => (
            <tr key={log.id}>
              <td className="muted">
                {new Date(log.created_at).toLocaleString()}
              </td>
              <td>{log.event}</td>
              <td>{log.action ?? "—"}</td>
              <td>{log.repo_full_name ?? "—"}</td>
              <td>
                <span className={`badge ${log.signature_valid ? "completed" : "failed"}`}>
                  {log.signature_valid ? "valid" : "invalid"}
                </span>
              </td>
              <td>{log.processed ? "✅" : "—"}</td>
              <td className="muted">{log.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data && data.length === 0 && <p className="muted">No deliveries yet.</p>}
    </div>
  );
}
