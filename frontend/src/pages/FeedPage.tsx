import { useEffect, useState } from "react";
import { apiGet } from "../api";
import ArticleCard from "../components/ArticleCard";
import type { Article } from "../types";

const CATEGORIES = [
  "tech",
  "business",
  "politics",
  "world",
  "sports",
  "science",
  "health",
  "culture",
  "other",
];

export default function FeedPage() {
  const [articles, setArticles] = useState<Article[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [category, setCategory] = useState("");
  const [lang, setLang] = useState("");

  useEffect(() => {
    setArticles(null);
    setError(null);
    apiGet<Article[]>("/articles", { category, lang, limit: 50 })
      .then(setArticles)
      .catch((e: Error) => setError(e.message));
  }, [category, lang]);

  return (
    <>
      <div className="filters">
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select value={lang} onChange={(e) => setLang(e.target.value)}>
          <option value="">All languages</option>
          <option value="en">English</option>
          <option value="tr">Türkçe</option>
        </select>
      </div>
      {error && <div className="state error">{error}</div>}
      {!error && articles === null && <div className="state">Loading…</div>}
      {articles?.length === 0 && <div className="state">No articles match.</div>}
      {articles?.map((a) => <ArticleCard key={a.id} {...a} />)}
    </>
  );
}
