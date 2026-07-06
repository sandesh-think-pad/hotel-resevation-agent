import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Hotel Reservation Assistant",
  description: "Multi-agent hotel booking assistant demo",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="flex min-h-screen flex-col">
          <header className="border-b border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-900">
            <nav className="mx-auto flex max-w-5xl items-center gap-6 px-4 py-3">
              <span className="font-semibold">Hotel Reservation Assistant</span>
              <Link href="/chat" className="text-sm text-neutral-600 hover:text-brand-600 dark:text-neutral-300">
                Chat
              </Link>
              <Link href="/dashboard" className="text-sm text-neutral-600 hover:text-brand-600 dark:text-neutral-300">
                Dashboard
              </Link>
            </nav>
          </header>
          <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
        </div>
      </body>
    </html>
  );
}
