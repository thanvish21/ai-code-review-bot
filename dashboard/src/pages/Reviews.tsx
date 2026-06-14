import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAsync } from "../hooks";

export function Reviews() {
  const [params] = useSearchParams();
  const repoId = params.get("repo") ? Number(params.get("repo")) : undefined;
  const { data, error, loading } = useAsync(() => api.reviews(repoId), [repoId]);

  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;

  return (
    <div>
      <h2>Review history</h2>
      <table>
        <thead>
          <tr>
            <th>PR</th>
            <th>Title</th>
            <th>Status</th>
            <th>Decision</th>
            <th>Issues</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          {data?.map((r) => (
            <tr key={r.id}>
              <td>
                <Link to={`/reviews/${r.id}`}>#{r.pr_number}</Link>
              </td>
              <td>{r.pr_title}</td>
              <td>
                <span className={`badge ${r.status}`}>{r.status}</span>
              </td>
              <td>
                {r.decision && (
                  <span className={`badge ${r.decision}`}>{r.decision}</span>
                )}
              </td>
              <td>
                🔴 {r.critical_count} 🟡 {r.warning_count} 🔵 {r.suggestion_count}
              </td>
              <td className="muted">{r.duration_seconds}s</td>
            </tr>
          ))}
        </tbody>
      </table>
      {data && data.length === 0 && <p className="muted">No reviews yet.</p>}
    </div>
  );
}
