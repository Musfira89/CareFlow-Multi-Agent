import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "CareFlow — Patient Operations Platform",
  description:
    "Multi-agent patient operations: intake, routing, scheduling, follow-ups and insights.",
};

const NAV = [
  { href: "/", label: "Patient" },
  { href: "/frontdesk", label: "Front Desk" },
  { href: "/manager", label: "Manager" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <div className="flex min-h-screen">
          <aside className="flex w-60 shrink-0 flex-col bg-slate-900 px-4 py-6 text-slate-200">
            <div className="mb-8 px-2">
              <p className="text-lg font-bold text-white">
                Care<span className="text-brand-500">Flow</span>
              </p>
              <p className="mt-1 text-xs text-slate-400">
                Patient operations platform
              </p>
            </div>
            <nav className="space-y-1">
              {NAV.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className="block rounded-lg px-3 py-2 text-sm font-medium hover:bg-slate-800 hover:text-white"
                >
                  {item.label}
                </Link>
              ))}
            </nav>
            <p className="mt-auto px-2 text-[11px] leading-relaxed text-slate-500">
              Demo with synthetic data. Operations only — never medical advice;
              clinical cases are escalated to humans.
            </p>
          </aside>
          <main className="flex-1 px-8 py-8">{children}</main>
        </div>
      </body>
    </html>
  );
}
