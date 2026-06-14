import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api, RepoConfig } from "../api";

const CATEGORY_LABELS: Record<string, string> = {
  bug: "Logic bugs",
  null_safety: "Null / None safety",
  security: "Security vulnerabilities",
  secrets: "Hardcoded secrets",
  performance: "Performance issues",
  error_handling: "Error handling",
  concurrency: "Concurrency / races",
  maintainability: "Maintainability",
  style: "Style (noisy)",
};

export function RepoConfigPage() {
  const { repoId } = useParams();
  const id = Number(repoId);
  const [config, setConfig] = useState<RepoConfig | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.repoConfig(id).then(setConfig).catch((e) => setError(String(e)));
  }, [id]);

  if (error) return <p className="error">{error}</p>;
  if (!config) return <p className="muted">Loading…</p>;

  const toggleCategory = (key: string) => {
    setConfig({
      ...config,
      rule_categories: {
        ...config.rule_categories,
        [key]: !config.rule_categories[key],
      },
    });
  };

  const save = async () => {
    setSaving(true);
    try {
      const updated = await api.updateConfig(id, config);
      setConfig(updated);
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <h2>Repository configuration</h2>

      <div className="card" style={{ marginBottom: "1.5rem" }}>
        <div className="toggle-row">
          <div>
            <strong>Reviews enabled</strong>
            <div className="desc">Master switch for AI review on this repo.</div>
          </div>
          <input
            type="checkbox"
            checked={config.enabled}
            onChange={(e) => setConfig({ ...config, enabled: e.target.checked })}
          />
        </div>
        <div className="toggle-row">
          <div>
            <strong>Post clean reviews</strong>
            <div className="desc">Comment even when no issues are found.</div>
          </div>
          <input
            type="checkbox"
            checked={config.post_clean_reviews}
            onChange={(e) =>
              setConfig({ ...config, post_clean_reviews: e.target.checked })
            }
          />
        </div>
        <div className="toggle-row">
          <div>
            <strong>Block threshold</strong>
            <div className="desc">Minimum severity that requests changes.</div>
          </div>
          <select
            value={config.block_threshold}
            onChange={(e) =>
              setConfig({
                ...config,
                block_threshold: e.target.value as RepoConfig["block_threshold"],
              })
            }
          >
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="suggestion">Suggestion</option>
          </select>
        </div>
      </div>

      <div className="card">
        <h3>Rule categories</h3>
        {Object.keys(CATEGORY_LABELS).map((key) => (
          <div className="toggle-row" key={key}>
            <span>{CATEGORY_LABELS[key]}</span>
            <input
              type="checkbox"
              checked={!!config.rule_categories[key]}
              onChange={() => toggleCategory(key)}
            />
          </div>
        ))}
      </div>

      <div style={{ marginTop: "1.5rem" }}>
        <button onClick={save} disabled={saving}>
          {saving ? "Saving…" : "Save configuration"}
        </button>
      </div>
    </div>
  );
}
