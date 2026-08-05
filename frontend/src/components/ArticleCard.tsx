interface Props {
  title: string;
  url: string;
  feed: string;
  lang: string | null;
  category: string | null;
  summary: string | null;
  sentiment: string | null;
  published_at: string | null;
  similarity?: number;
}

function timeAgo(iso: string | null): string {
  if (!iso) return "";
  const minutes = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 48) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default function ArticleCard(props: Props) {
  return (
    <article className="card">
      <h3>
        <a href={props.url} target="_blank" rel="noreferrer">
          {props.title}
        </a>
      </h3>
      {props.summary && <p className="summary">{props.summary}</p>}
      <div className="meta">
        {props.category && <span className="chip">{props.category}</span>}
        {props.sentiment && <span className="chip plain">{props.sentiment}</span>}
        <span>{props.feed}</span>
        {props.lang && <span>{props.lang.toUpperCase()}</span>}
        <span>{timeAgo(props.published_at)}</span>
        {props.similarity !== undefined && (
          <span className="similarity">{(props.similarity * 100).toFixed(0)}% match</span>
        )}
      </div>
    </article>
  );
}
