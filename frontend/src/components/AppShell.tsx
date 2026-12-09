"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  Briefcase,
  Building2,
  ClipboardCheck,
  Compass,
  Cpu,
  LayoutDashboard,
  LogIn,
  LogOut,
  Rocket,
  Settings,
} from "lucide-react";
import { apiFetch, AuthUser, clearAuthSession, getStoredUser } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Career Dashboard", icon: LayoutDashboard },
  { href: "/opportunities", label: "Opportunity Finder", icon: Briefcase },
  { href: "/companies", label: "1,390 Company Leads", icon: Building2 },
  { href: "/startups", label: "Startups & Outreach", icon: Rocket },
  { href: "/skills", label: "Skill Optimizer & CV", icon: Cpu },
  { href: "/tracker", label: "Kanban & Interview", icon: ClipboardCheck },
  { href: "/notifications", label: "Alerts & Notifications", icon: Bell },
  { href: "/settings", label: "Account & Privacy", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    const sync = () => setUser(getStoredUser());
    sync();
    window.addEventListener("auth-changed", sync);
    return () => window.removeEventListener("auth-changed", sync);
  }, []);

  const handleLogout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore if token already expired
    }
    clearAuthSession();
  };

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="w-64 shrink-0 bg-slate-900 text-slate-100 flex flex-col border-r border-slate-800">
        <div className="p-5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-600 flex items-center justify-center">
              <Compass className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="font-bold text-base tracking-tight">JOBWITH EZY1</div>
              <div className="text-[11px] text-slate-400">Global Career Intelligence</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  active
                    ? "bg-blue-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400 space-y-1">
          <div className="font-semibold text-slate-200">Batch 4 Verified Ledger</div>
          <div>1,390 discovery leads · 24 sheets</div>
          <div>Phase 1 RBAC & Provenance</div>
        </div>
      </aside>

      <main className="flex-1 min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-600">
              JOBWITH EZY1 · Skills-First Global Platform
            </span>
            <p className="text-xs text-slate-500">
              Verified opportunities, mathematical skill roadmaps, and transparent evidence.
            </p>
          </div>
          <div className="flex items-center gap-3 text-xs">
            {user ? (
              <div className="flex items-center gap-2.5">
                <span className="px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 font-medium">
                  {user.full_name} ({user.role})
                </span>
                <button
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
                >
                  <LogOut className="w-3.5 h-3.5" /> Logout
                </button>
              </div>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-blue-600 text-white font-medium hover:bg-blue-700"
              >
                <LogIn className="w-3.5 h-3.5" /> Sign In / Register
              </Link>
            )}
          </div>
        </header>

        <div className="p-6 max-w-7xl mx-auto">{children}</div>
      </main>
    </div>
  );
}
