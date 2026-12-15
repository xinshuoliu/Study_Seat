"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmt, Spot } from "@/lib/api";

const SpotMap = dynamic(() => import("@/components/SpotMap"), { ssr: false });
const PAGE_SIZE = 25;

export default function Home() {
  const [spots, setSpots] = useState<Spot[]>([]);
  const [q, setQ] = useState("");
  const [type, setType] = useState("");
  const [minRating, setMinRating] = useState("");
  const [error, setError] = useState("");
  const [view, setView] = useState<"list" | "map">("list");
  const [page, setPage] = useState(0);

  useEffect(() => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (type) params.set("type", type);
    if (minRating) params.set("min_rating", minRating);
    params.set("limit", "5000");
    api<Spot[]>(`/spots?${params}`).then(setSpots).catch((e) => setError(String(e)));
  }, [q, type, minRating]);

  useEffect(() => setPage(0), [q, type, minRating]);
  const shown = spots.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);

  return (
    <>
      <div className="row">
        <input placeholder="Search by name" value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">All types</option>
          <option value="library">Library</option>
          <option value="cafe">Cafe</option>
          <option value="park">Park</option>
          <option value="other">Other</option>
        </select>
        <select value={minRating} onChange={(e) => setMinRating(e.target.value)}>
          <option value="">Any rating</option>
          <option value="3">3+ stars</option>
          <option value="4">4+ stars</option>
        </select>
        <button className={view === "list" ? "" : "secondary"} onClick={() => setView("list")}>List</button>
        <button className={view === "map" ? "" : "secondary"} onClick={() => setView("map")}>Map</button>
      </div>
      <p className="muted">{spots.length} spots</p>
      {view === "map" && <SpotMap spots={spots} />}
      {error && <p className="error">Could not reach the API. {error}</p>}
      {!error && spots.length === 0 && <p className="muted">No spots yet. Add the first one.</p>}
      {view === "list" && shown.map((s) => (
        <Link key={s.id} href={`/spots/${s.id}`} style={{ textDecoration: "none", color: "inherit" }}>
          <div className="card">
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{s.name}</strong>
              <span>{fmt(s.avg_overall)} / 5 ({s.review_count})</span>
            </div>
            <div className="muted">
              {s.type}
              {s.current_crowd !== null && ` · busy right now: ${fmt(s.current_crowd)} / 5`}
            </div>
            <div className="row" style={{ marginTop: 6 }}>
              {s.top_tags.map((t) => (
                <span key={t} className="tag">{t}</span>
              ))}
            </div>
          </div>
        </Link>
      ))}
      {view === "list" && spots.length > PAGE_SIZE && (
        <div className="row">
          <button className="secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="muted">Page {page + 1} of {Math.ceil(spots.length / PAGE_SIZE)}</span>
          <button className="secondary" disabled={(page + 1) * PAGE_SIZE >= spots.length} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </>
  );
}
