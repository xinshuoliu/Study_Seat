"use client";

import { createClient } from "@supabase/supabase-js";
import { useEffect, useState } from "react";

const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;

// Null when the Supabase env vars are not set; the site still works for browsing.
export const supabase = url && key ? createClient(url, key) : null;

export async function accessToken(): Promise<string | null> {
  if (!supabase) return null;
  const { data } = await supabase.auth.getSession();
  return data.session?.access_token ?? null;
}

/** The signed-in user's email, null when signed out, undefined while the session is loading. */
export function useUserEmail(): string | null | undefined {
  const [email, setEmail] = useState<string | null | undefined>(supabase ? undefined : null);
  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getSession().then(({ data }) => setEmail(data.session?.user.email ?? null));
    const { data } = supabase.auth.onAuthStateChange((_event, session) => setEmail(session?.user.email ?? null));
    return () => data.subscription.unsubscribe();
  }, []);
  return email;
}

export function signInWithGoogle() {
  supabase?.auth.signInWithOAuth({ provider: "google", options: { redirectTo: window.location.href } });
}
