import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Study Seat",
  description: "Rate and find the best places to study",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <main>
          <header className="row" style={{ justifyContent: "space-between", marginBottom: 16 }}>
            <Link href="/" style={{ textDecoration: "none" }}>
              <h1>Study Seat</h1>
            </Link>
            <Link href="/spots/new">+ Add a spot</Link>
          </header>
          {children}
        </main>
      </body>
    </html>
  );
}
