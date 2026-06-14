export interface Repo {
  id: number;
  full_name: string;
  owner: string;
  name: string;
  private: boolean;
  default_branch: string;
  created_at: string;
}

export interface RepoConfig {
  enabled: boolean;
  rule_categories: Record<string, boolean>;
  block_threshold: "critical" | "warning" | "suggestion";
  post_clean_reviews: boolean;
}

export interface Review {
  id: number;
  pr_number: number;
  pr_title: string;
  head_sha: string;
  status: string;
  decision: string | null;
  summary: string;
  files_reviewed: number;
  issues_found: number;
  critical_count: number;
  warning_count: number;
  suggestion_count: number;
  tokens_used: number;
  duration_seconds: number;
  created_at: string;
  completed_at: string | null;
}

export interface Comment {
  file_path: string;
  line: number;
  severity: string;
  category: string;
  title: string;
  body: string;
  suggestion: string | null;
  language: string | null;
  posted: boolean;
}

export interface ReviewDetail extends Review {
  comments: Comment[];
}

export interface WebhookLog {
  id: number;
  delivery_id: string;
  event: string;
  action: string | null;
  repo_full_name: string | null;
  signature_valid: boolean;
  processed: boolean;
  status_code: number;
  detail: string | null;
  created_at: string;
}

export interface Analytics {
  total_reviews: number;
  total_issues: number;
  bugs_caught: number;
  estimated_minutes_saved: number;
  issues_by_severity: Record<string, number>;
  issues_by_category: Record<string, number>;
  issues_by_language: Record<string, number>;
  avg_review_seconds: number;
}

async function get<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function put<T>(url: string, body: unknown): Promise<T> {
  const res = await fetch(url, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

export const api = {
  repos: () => get<Repo[]>("/api/repos"),
  repoConfig: (id: number) => get<RepoConfig>(`/api/repos/${id}/config`),
  updateConfig: (id: number, body: Partial<RepoConfig>) =>
    put<RepoConfig>(`/api/repos/${id}/config`, body),
  reviews: (repoId?: number) =>
    get<Review[]>(`/api/reviews${repoId ? `?repo_id=${repoId}` : ""}`),
  review: (id: number) => get<ReviewDetail>(`/api/reviews/${id}`),
  analytics: (repoId?: number) =>
    get<Analytics>(`/api/analytics${repoId ? `?repo_id=${repoId}` : ""}`),
  webhookLogs: () => get<WebhookLog[]>("/api/webhook-logs"),
};
