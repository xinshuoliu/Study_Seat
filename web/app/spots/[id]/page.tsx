"use client";

import { useParams } from "next/navigation";
import { ChangeEvent, FormEvent, useCallback, useEffect, useState } from "react";
import { api, fmt, Photo, Review, Spot } from "@/lib/api";
import { signInWithGoogle, useUserEmail } from "@/lib/supabase";

const SUB_RATINGS = ["noise", "wifi", "outlets", "seating", "comfort", "crowding"] as const;
const TAGS = ["late night", "group friendly", "silent", "has food", "free"];

function SignInPrompt({ what, loading }: { what: string; loading: boolean }) {
  if (loading) return null;
  return (
    <p className="muted">
      <button onClick={signInWithGoogle}>Sign in with Google</button> to {what}.
    </p>
  );
}

export default function SpotPage() {
  const { id } = useParams<{ id: string }>();
  const [spot, setSpot] = useState<Spot | null>(null);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [photos, setPhotos] = useState<Photo[]>([]);
  const email = useUserEmail();
  const [tags, setTags] = useState<string[]>([]);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setSpot(await api<Spot>(`/spots/${id}`));
      setReviews(await api<Review[]>(`/spots/${id}/reviews`));
      setPhotos(await api<Photo[]>(`/spots/${id}/photos`));
    } catch (e) {
      setError(String(e));
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  async function checkin(level: number) {
    try {
      await api(`/spots/${id}/checkins`, { method: "POST", body: JSON.stringify({ crowd_level: level }) });
      setError("");
      load();
    } catch (err) {
      setError(String(err));
    }
  }

  async function uploadPhoto(e: ChangeEvent<HTMLInputElement>) {
    const input = e.target;
    const file = input.files?.[0];
    if (!file) return;
    const body = new FormData();
    body.append("file", file);
    try {
      await api(`/spots/${id}/photos`, { method: "POST", body });
      setError("");
      load();
    } catch (err) {
      setError(String(err));
    }
    input.value = "";
  }

  async function submitReview(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const f = new FormData(form);
    const body: Record<string, unknown> = { overall: Number(f.get("overall")), tags, text: f.get("text") || null };
    for (const k of SUB_RATINGS) if (f.get(k)) body[k] = Number(f.get(k));
    if (f.get("purchase_required")) body.purchase_required = f.get("purchase_required") === "yes";
    try {
      await api(`/spots/${id}/reviews`, { method: "POST", body: JSON.stringify(body) });
      form.reset();
      setTags([]);
      setError("");
      load();
    } catch (err) {
      setError(String(err).startsWith("Error: 409") ? "You have already reviewed this spot." : String(err));
    }
  }

  if (error && !spot) return <p className="error">{error}</p>;
  if (!spot) return <p className="muted">Loading...</p>;

  return (
    <>
      <h2>{spot.name}</h2>
      <p className="muted">
        {spot.type}
        {spot.address && ` · ${spot.address}`}
        {spot.hours && ` · ${spot.hours}`}
      </p>
      <div className="card">
        <strong>{fmt(spot.avg_overall)} / 5</strong> from {spot.review_count} reviews
        <div className="grid" style={{ marginTop: 8 }}>
          {SUB_RATINGS.map((k) => (
            <div key={k} className="muted">{k}: {fmt(spot[`avg_${k}` as const])}</div>
          ))}
        </div>
      </div>

      <div className="card">
        <strong>How busy is it right now?</strong>{" "}
        {spot.current_crowd !== null && <span className="muted">(recent average {fmt(spot.current_crowd)} / 5)</span>}
        {email ? (
          <div className="row" style={{ marginTop: 8 }}>
            {[1, 2, 3, 4, 5].map((n) => (
              <button key={n} className="secondary" onClick={() => checkin(n)}>
                {n}{n === 1 ? " empty" : n === 5 ? " packed" : ""}
              </button>
            ))}
          </div>
        ) : (
          <SignInPrompt what="report how busy it is" loading={email === undefined} />
        )}
        {error && <p className="error">{error}</p>}
      </div>

      <div className="card">
        <strong>Photos</strong>
        {photos.length === 0 && <p className="muted">No photos yet.</p>}
        <div className="grid" style={{ marginTop: 8 }}>
          {photos.map((p) => (
            // eslint-disable-next-line @next/next/no-img-element
            <img key={p.id} src={p.url} alt={`Photo of ${spot.name}`} style={{ width: "100%", borderRadius: 8 }} />
          ))}
        </div>
        {email ? (
          <p>
            <label>Add a photo (JPEG, PNG or WebP, up to 5 MB)</label>
            <input type="file" accept="image/jpeg,image/png,image/webp" onChange={uploadPhoto} />
          </p>
        ) : (
          <SignInPrompt what="add a photo" loading={email === undefined} />
        )}
      </div>

      {!email ? (
        <div className="card">
          <strong>Write a review</strong>
          <SignInPrompt what="write a review" loading={email === undefined} />
        </div>
      ) : (
      <form onSubmit={submitReview} className="card">
        <strong>Write a review</strong>
        <label>Overall (1 to 5)</label>
        <select name="overall" required defaultValue="">
          <option value="" disabled>Choose</option>
          {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
        </select>
        <div className="grid">
          {SUB_RATINGS.map((k) => (
            <div key={k}>
              <label>{k} (1 to 5)</label>
              <select name={k} defaultValue="">
                <option value="">Skip</option>
                {[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}
              </select>
            </div>
          ))}
        </div>
        <label>Do you have to buy something?</label>
        <select name="purchase_required" defaultValue="">
          <option value="">Not sure</option>
          <option value="yes">Yes</option>
          <option value="no">No</option>
        </select>
        <label>Tags</label>
        <div className="row">
          {TAGS.map((t) => (
            <button
              type="button"
              key={t}
              className={tags.includes(t) ? "" : "secondary"}
              onClick={() => setTags((cur) => (cur.includes(t) ? cur.filter((x) => x !== t) : [...cur, t]))}
            >
              {t}
            </button>
          ))}
        </div>
        <label>Comments</label>
        <textarea name="text" rows={3} style={{ width: "100%" }} />
        <p><button type="submit">Post review</button></p>
        {error && <p className="error">{error}</p>}
      </form>
      )}

      {reviews.map((r) => (
        <div key={r.id} className="card">
          <strong>{r.overall} / 5</strong>{" "}
          <span className="muted">{new Date(r.created_at).toLocaleDateString()}</span>
          {r.text && <p>{r.text}</p>}
          <div className="row">{r.tags.map((t) => <span key={t} className="tag">{t}</span>)}</div>
        </div>
      ))}
    </>
  );
}
