"use client";

import { signInWithGoogle, supabase, useUserEmail } from "@/lib/supabase";

export default function AuthButton() {
  const email = useUserEmail();
  if (!supabase || email === undefined) return null;
  if (email === null) return <button onClick={signInWithGoogle}>Sign in with Google</button>;
  return (
    <span className="row">
      <span className="muted">{email}</span>
      <button className="secondary" onClick={() => supabase?.auth.signOut()}>Sign out</button>
    </span>
  );
}
