import { useParams } from "react-router-dom";
import { api } from "../api";
import { useAsync } from "../hooks";

export function ReviewDetailPage() {
  const { reviewId } = useParams();
  const id = Number(reviewId);
  const { data, error, loading } = useAsync(() => api.review(id), [id]);

  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;
  if (!data) return null;

  return (
    <div>
      <h2>
        PR #{data.pr_number}: {data.pr_title}
      </h2>
      <p className="muted">
        {data.files_reviewed} files reviewed · {data.tokens_used} tokens ·{" "}
        {data.duration_seconds}s ·{" "}
        <span className={`badge ${data.decision ?? ""}`}>{data.decision}</span>
      </p>

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <h3>Summary</h3>
        <p style={{ whiteSpace: "pre-wrap" }}>{data.summary}</p>
      </div>

      <h3>Findings ({data.comments.length})</h3>
      {data.comments.map((c, i) => (
        <div key={i} className={`finding ${c.severity}`}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <strong>{c.title}</strong>
            <span className={`badge ${c.severity}`}>{c.severity}</span>
          </div>
          <div className="muted" style={{ fontSize: 13, margin: "4px 0" }}>
            {c.file_path}:{c.line} · {c.category} · {c.language ?? "text"}
          </div>
          <p style={{ whiteSpace: "pre-wrap" }}>{c.body}</p>
          {c.suggestion && (
            <pre>
              <code>{c.suggestion}</code>
            </pre>
          )}
        </div>
      ))}
      {data.comments.length === 0 && (
        <p className="muted">No issues found — clean review. ✅</p>
      )}
    </div>
  );
}
