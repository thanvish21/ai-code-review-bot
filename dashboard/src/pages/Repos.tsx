import { Link } from "react-router-dom";
import { api } from "../api";
import { useAsync } from "../hooks";

export function Repos() {
  const { data, error, loading } = useAsync(() => api.repos());

  if (loading) return <p className="muted">Loading…</p>;
  if (error) return <p className="error">{error}</p>;

  return (
    <div>
      <h2>Repositories</h2>
      {data && data.length === 0 && (
        <p className="muted">
          No repositories yet. Install the GitHub App on a repo to get started.
        </p>
      )}
      <table>
        <thead>
          <tr>
            <th>Repository</th>
            <th>Visibility</th>
            <th>Default branch</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {data?.map((repo) => (
            <tr key={repo.id}>
              <td>{repo.full_name}</td>
              <td>{repo.private ? "Private" : "Public"}</td>
              <td>{repo.default_branch}</td>
              <td>
                <Link to={`/repos/${repo.id}/config`}>Configure</Link>
                {" · "}
                <Link to={`/reviews?repo=${repo.id}`}>Reviews</Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
