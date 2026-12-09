"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Download, RefreshCw, Shield, Trash2 } from "lucide-react";
import { apiFetch, clearAuthSession } from "@/lib/api";

interface MeResponse {
  id: number;
  email: string;
  full_name: string;
  role: string;
  email_verified: boolean;
  consents: { consent_type: string; granted: boolean }[];
}

export default function SettingsPage() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [runs, setRuns] = useState<{ id: number; source_name: string; records_processed: number; status: string }[]>([]);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = () => {
    apiFetch<MeResponse>("/api/auth/me")
      .then((u) => {
        setMe(u);
        if (u.role === "Administrator") {
          apiFetch<{ items: { id: number; source_name: string; records_processed: number; status: string }[] }>(
            "/api/admin/ingestion-runs"
          ).then((r) => setRuns(r.items));
        }
      })
      .catch(() => setMe(null));
  };

  useEffect(() => {
    load();
  }, []);

  const toggleConsent = async (consentType: string, granted: boolean) => {
    await apiFetch("/api/auth/consent", {
      method: "POST",
      body: JSON.stringify({ consent_type: consentType, granted }),
    });
    setMsg(`Updated consent: ${consentType}`);
    load();
  };

  const exportData = async () => {
    const data = await apiFetch<Record<string, unknown>>("/api/auth/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "jobwithezy1-account-export.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const deleteAccount = async () => {
    if (!confirm("Permanently delete your account and personal records?")) return;
    await apiFetch("/api/auth/account", { method: "DELETE" });
    clearAuthSession();
    setMe(null);
    setMsg("Account deleted.");
  };

  const reimportWorkbook = async () => {
    setErr("");
    try {
      const res = await apiFetch<{ stats: Record<string, number> }>("/api/admin/reimport", { method: "POST" });
      setMsg(`Re-imported workbook: ${JSON.stringify(res.stats)}`);
      load();
    } catch (e) {
      setErr((e as Error).message);
    }
  };

  if (!me) {
    return (
      <div className="bg-white p-6 rounded-xl border border-slate-200 max-w-xl space-y-3">
        <h1 className="text-lg font-bold">Account, Privacy & Consent Settings</h1>
        <p className="text-xs text-slate-600">Sign in to manage consent records, export your personal data, or delete your account.</p>
        <Link href="/login" className="inline-block px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium">
          Go to Sign In / Register
        </Link>
      </div>
    );
  }

  const aiConsent = me.consents.find((c) => c.consent_type === "ai_training")?.granted || false;

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-xl font-bold">Account, Privacy & RBAC Administration</h1>
        <p className="text-xs text-slate-500">
          Signed in as <strong>{me.full_name}</strong> ({me.email}) · Role: <strong>{me.role}</strong> ·{" "}
          {me.email_verified ? "Email Verified" : "Email Unverified"}
        </p>
      </div>

      {msg && <div className="p-3 rounded-lg bg-emerald-50 text-emerald-700 text-xs">{msg}</div>}
      {err && <div className="p-3 rounded-lg bg-rose-50 text-rose-700 text-xs">{err}</div>}

      <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
        <h2 className="font-semibold text-sm flex items-center gap-2">
          <Shield className="w-4 h-4 text-blue-600" /> Privacy & Consent Management
        </h2>
        <label className="flex items-center justify-between text-xs p-3 rounded-lg bg-slate-50 border border-slate-200">
          <span>Allow anonymized interaction feedback for recommendation evaluation</span>
          <input
            type="checkbox"
            checked={aiConsent}
            onChange={(e) => toggleConsent("ai_training", e.target.checked)}
          />
        </label>
        <div className="flex flex-wrap gap-3">
          <button
            onClick={exportData}
            className="px-4 py-2 rounded-lg border border-slate-200 text-xs font-medium inline-flex items-center gap-1.5 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" /> Export My Data (JSON)
          </button>
          <button
            onClick={deleteAccount}
            className="px-4 py-2 rounded-lg bg-rose-600 text-white text-xs font-medium inline-flex items-center gap-1.5 hover:bg-rose-700"
          >
            <Trash2 className="w-3.5 h-3.5" /> Delete Account
          </button>
        </div>
      </div>

      {me.role === "Administrator" && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm">Admin Ingestion & Audit Runs</h2>
            <button
              onClick={reimportWorkbook}
              className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium inline-flex items-center gap-1"
            >
              <RefreshCw className="w-3.5 h-3.5" /> Re-import Batch 4 Workbook
            </button>
          </div>
          <div className="space-y-2 text-xs">
            {runs.map((r) => (
              <div key={r.id} className="p-2.5 rounded bg-slate-50 border border-slate-100 flex justify-between">
                <span>
                  #{r.id} · {r.source_name} ({r.status})
                </span>
                <span className="font-semibold">{r.records_processed} records</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
