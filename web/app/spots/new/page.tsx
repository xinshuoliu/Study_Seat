"use client";

import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { api, Spot } from "@/lib/api";

export default function NewSpot() {
  const router = useRouter();
  const [error, setError] = useState("");

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const num = (k: string) => (f.get(k) ? Number(f.get(k)) : null);
    try {
      const spot = await api<Spot>("/spots", {
        method: "POST",
        body: JSON.stringify({
          name: f.get("name"),
          type: f.get("type"),
          address: f.get("address") || null,
          hours: f.get("hours") || null,
          lat: num("lat"),
          lon: num("lon"),
        }),
      });
      router.push(`/spots/${spot.id}`);
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <form onSubmit={submit} className="card">
      <h2>Add a study spot</h2>
      <label>Name</label>
      <input name="name" required />
      <label>Type</label>
      <select name="type" defaultValue="cafe">
        <option value="library">Library</option>
        <option value="cafe">Cafe</option>
        <option value="park">Park</option>
        <option value="other">Other</option>
      </select>
      <label>Address</label>
      <input name="address" />
      <label>Hours</label>
      <input name="hours" placeholder="Mon-Fri 8am-10pm" />
      <div className="row">
        <div><label>Latitude</label><input name="lat" type="number" step="any" /></div>
        <div><label>Longitude</label><input name="lon" type="number" step="any" /></div>
      </div>
      <p><button type="submit">Save spot</button></p>
      {error && <p className="error">{error}</p>}
    </form>
  );
}
