import { accessToken } from "./supabase";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Spot = {
  id: number;
  name: string;
  type: string;
  address: string | null;
  lat: number | null;
  lon: number | null;
  hours: string | null;
  review_count: number;
  avg_overall: number | null;
  avg_noise: number | null;
  avg_wifi: number | null;
  avg_outlets: number | null;
  avg_seating: number | null;
  avg_comfort: number | null;
  avg_crowding: number | null;
  top_tags: string[];
  current_crowd: number | null;
  distance_km: number | null;
};

export type Review = {
  id: number;
  spot_id: number;
  overall: number;
  noise: number | null;
  wifi: number | null;
  outlets: number | null;
  seating: number | null;
  comfort: number | null;
  crowding: number | null;
  purchase_required: boolean | null;
  tags: string[];
  text: string | null;
  created_at: string;
};

export type Photo = {
  id: number;
  spot_id: number;
  url: string;
  created_at: string;
};

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  // For uploads (FormData) the browser must set the Content-Type itself, with the multipart boundary.
  if (!(init?.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = await accessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(`${API_URL}${path}`, { ...init, headers, cache: "no-store" });
  if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const fmt = (n: number | null) => (n === null ? "n/a" : n.toFixed(1));
