import { useEffect, useState } from "react";
import { apiGet } from "../api";
import Bars from "../components/Bars";
import type { TrendsResponse } from "../types";

export default function TrendsPage() {
  const [days, setDays] = useState(1);
  const [data, setData] = useState<TrendsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setData(null);
    apiGet<TrendsResponse>("/trends", { days })
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [days]);

  if (error) return <div className="state error">{error}</div>;
  if (!data) return <div className="state">Loading…</div>;

  const categories = Object.entries(data.categories)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count);

  return (
    <>
      <div className="filters">
        <select value={days} onChange={(e) => setDays(Number(e.target.value))}>
          <option value={1}>Last 24 hours</option>
          <option value={3}>Last 3 days</option>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
      </div>
      <section>
        <h2>Categories</h2>
        <Bars rows={categories} />
      </section>
      <section>
        <h2>Top entities</h2>
        <Bars
          rows={data.top_entities.map((e) => ({
            name: e.name,
            suffix: e.type,
            count: e.count,
          }))}
        />
      </section>
    </>
  );
}
