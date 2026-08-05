interface Row {
  name: string;
  count: number;
  suffix?: string;
}

export default function Bars({ rows }: { rows: Row[] }) {
  if (rows.length === 0) return <div className="state">No data yet.</div>;
  const max = Math.max(...rows.map((r) => r.count));
  return (
    <div className="bars">
      {rows.map((row) => (
        <div className="bar-row" key={row.name + (row.suffix ?? "")}>
          <span className="name" title={row.name}>
            {row.name}
            {row.suffix ? ` · ${row.suffix}` : ""}
          </span>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${(row.count / max) * 100}%` }} />
          </div>
          <span className="count">{row.count}</span>
        </div>
      ))}
    </div>
  );
}
