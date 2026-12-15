"use client";

import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import { useEffect, useRef } from "react";
import { fmt, Spot } from "@/lib/api";

const COLORS: Record<string, string> = { library: "#2b6cb0", cafe: "#8a4b1f", park: "#2f855a", other: "#666" };
const MONTREAL: [number, number] = [45.52, -73.6];

function escapeHtml(s: string) {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

export default function SpotMap({ spots }: { spots: Spot[] }) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const cluster = useRef<L.MarkerClusterGroup | null>(null);

  useEffect(() => {
    if (!el.current || map.current) return;
    map.current = L.map(el.current).setView(MONTREAL, 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map.current);
    cluster.current = L.markerClusterGroup({ chunkedLoading: true }).addTo(map.current);
    return () => {
      map.current?.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const group = cluster.current;
    if (!group) return;
    group.clearLayers();
    for (const s of spots) {
      if (s.lat === null || s.lon === null) continue;
      const color = COLORS[s.type] ?? COLORS.other;
      L.circleMarker([s.lat, s.lon], { radius: 8, color, fillColor: color, fillOpacity: 0.8, weight: 1 })
        .bindPopup(
          `<strong>${escapeHtml(s.name)}</strong><br>${escapeHtml(s.type)} · ${fmt(s.avg_overall)} / 5 (${s.review_count})` +
            `<br><a href="/spots/${s.id}">Open</a>`,
        )
        .addTo(group);
    }
  }, [spots]);

  return <div ref={el} style={{ height: 480, borderRadius: 10, border: "1px solid #e6dfd5", marginTop: 12 }} />;
}
