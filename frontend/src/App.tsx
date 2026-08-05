import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import FeedPage from "./pages/FeedPage";
import OpsPage from "./pages/OpsPage";
import SearchPage from "./pages/SearchPage";
import TrendsPage from "./pages/TrendsPage";

export default function App() {
  return (
    <div className="layout">
      <header className="topbar">
        <div className="brand">
          easy<span>news</span>
        </div>
        <nav className="nav">
          <NavLink to="/feed">Feed</NavLink>
          <NavLink to="/search">Search</NavLink>
          <NavLink to="/trends">Trends</NavLink>
          <NavLink to="/ops">Ops</NavLink>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<Navigate to="/feed" replace />} />
        <Route path="/feed" element={<FeedPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/trends" element={<TrendsPage />} />
        <Route path="/ops" element={<OpsPage />} />
      </Routes>
    </div>
  );
}
