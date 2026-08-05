import { useEffect, useState } from "react";
import { apiGet } from "../api";
import type { DlqEntry, FeedHealth, Metrics } from "../types";

export default function OpsPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [feeds, setFeeds] = useState<FeedHealth[]>([]);
  const [dlq, setDlq] = useState<DlqEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiGet<Metrics>("/metrics"),
      apiGet<FeedHealth[]>("/feeds/health"),
      apiGet<DlqEntry[]>("/dlq", { limit: 10 }),
    ])
      .then(([m, f, d]) => {
        setMetrics(m);
        setFeeds(f);
        setDlq(d);
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <div className="state error">{error}</div>;
  if (!metrics) return <div className="state">Loading…</div>;

  const tiles = [
    { label: "Articles", value: metrics.articles_total.toLocaleString() },
    { label: "Enriched", value: (metrics.articles_by_status.enriched ?? 0).toLocaleString() },
    { label: "Embedded", value: metrics.embeddings_total.toLocaleString() },
    { label: "LLM calls", value: metrics.llm.calls.toLocaleString() },
    { label: "Cache hit rate", value: `${(metrics.llm.cache_hit_rate * 100).toFixed(1)}%` },
    { label: "LLM cost (total)", value: `$${metrics.llm.cost_usd_total.toFixed(4)}` },
    { label: "LLM cost (today)", value: `$${metrics.llm.cost_usd_today.toFixed(4)}` },
    { label: "DLQ unresolved", value: metrics.dlq_unresolved.toLocaleString() },
  ];

  return (
    <>
      <section>
        <h2>Pipeline</h2>
        <div className="tiles">
          {tiles.map((t) => (
            <div className="tile" key={t.label}>
              <div className="value">{t.value}</div>
              <div className="label">{t.label}</div>
            </div>
          ))}
        </div>
      </section>
      <section>
        <h2>Feeds</h2>
        <table>
          <thead>
            <tr>
              <th>Feed</th>
              <th>Lang</th>
              <th>Status</th>
              <th>Last success</th>
            </tr>
          </thead>
          <tbody>
            {feeds.map((f) => (
              <tr key={f.id}>
                <td>{f.name}</td>
                <td>{f.lang.toUpperCase()}</td>
                <td className={f.consecutive_failures === 0 ? "ok" : "fail"}>
                  {f.consecutive_failures === 0
                    ? "healthy"
                    : `${f.consecutive_failures} failures`}
                </td>
                <td>
                  {f.last_success_at
                    ? new Date(f.last_success_at).toLocaleString()
                    : "never"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
      <section>
        <h2>Dead letters (latest 10)</h2>
        {dlq.length === 0 ? (
          <div className="state">Queue is clean.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Task</th>
                <th>Error</th>
                <th>When</th>
              </tr>
            </thead>
            <tbody>
              {dlq.map((d) => (
                <tr key={d.id}>
                  <td>{d.task_name.split(".").pop()}</td>
                  <td>{d.error.slice(0, 90)}</td>
                  <td>{new Date(d.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </>
  );
}
