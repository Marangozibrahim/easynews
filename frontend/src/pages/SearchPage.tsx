import { type FormEvent, useState } from "react";
import { apiGet } from "../api";
import ArticleCard from "../components/ArticleCard";
import type { SearchResult } from "../types";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 2) return;
    setLoading(true);
    setError(null);
    apiGet<SearchResult[]>("/search", { q: query.trim(), limit: 25 })
      .then(setResults)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }

  return (
    <>
      <form className="search-box" onSubmit={submit}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Semantic search — e.g. “central bank interest rates” or “yapay zeka”"
          autoFocus
        />
        <button type="submit" disabled={loading}>
          {loading ? "…" : "Search"}
        </button>
      </form>
      {error && <div className="state error">{error}</div>}
      {results?.length === 0 && <div className="state">Nothing similar found.</div>}
      {results?.map((r) => <ArticleCard key={r.id} {...r} />)}
      {results === null && !error && !loading && (
        <div className="state">
          Searches by meaning, not keywords — works across English and Turkish.
        </div>
      )}
    </>
  );
}
