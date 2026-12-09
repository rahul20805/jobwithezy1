"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, BookmarkCheck, BookmarkPlus, ExternalLink, Search, ShieldCheck } from "lucide-react";
import { apiFetch, OpportunityMatch } from "@/lib/api";

export default function OpportunitiesPage() {
  const [items, setItems] = useState<OpportunityMatch[]>([]);
  const [sheets, setSheets] = useState<{ sheet: string; count: number }[]>([]);
  const [q, setQ] = useState("");
  const [country, setCountry] = useState("");
  const [sourceSheet, setSourceSheet] = useState("");
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [savedOnly, setSavedOnly] = useState(false);
  const [eligibility, setEligibility] = useState("");
  const [loading, setLoading] = useState(true);
  const [savedMap, setSavedMap] = useState<Record<number, boolean>>({});
  const [trackedIds, setTrackedIds] = useState<Record<number, boolean>>({});

  const load = () => {
    setLoading(true);
    if (savedOnly) {
      apiFetch<{ ids: number[]; items: OpportunityMatch[] }>("/api/opportunities/saved/list")
        .then((res) => {
          setItems(res.items);
          const m: Record<number, boolean> = {};
          res.ids.forEach((id) => (m[id] = true));
          setSavedMap(m);
        })
        .finally(() => setLoading(false));
      return;
    }

    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (country) params.set("country", country);
    if (sourceSheet) params.set("source_sheet", sourceSheet);
    if (verifiedOnly) params.set("verified_only", "true");
    if (eligibility) params.set("eligibility", eligibility);
    params.set("limit", "100");

    Promise.all([
      apiFetch<{ items: OpportunityMatch[]; sheet_counts: { sheet: string; count: number }[] }>(
        `/api/opportunities?${params.toString()}`
      ),
      apiFetch<{ ids: number[] }>("/api/opportunities/saved/list"),
    ])
      .then(([res, savedRes]) => {
        setItems(res.items);
        setSheets(res.sheet_counts);
        const m: Record<number, boolean> = {};
        savedRes.ids.forEach((id) => (m[id] = true));
        setSavedMap(m);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [verifiedOnly, savedOnly, sourceSheet, eligibility]);

  const toggleBookmark = async (id: number) => {
    if (savedMap[id]) {
      await apiFetch(`/api/opportunities/${id}/save`, { method: "DELETE" });
      setSavedMap((p) => ({ ...p, [id]: false }));
    } else {
      await apiFetch(`/api/opportunities/${id}/save`, { method: "POST" });
      setSavedMap((p) => ({ ...p, [id]: true }));
    }
  };

  const saveToTracker = async (opp: OpportunityMatch) => {
    try {
      await apiFetch("/api/applications", {
        method: "POST",
        body: JSON.stringify({
          opportunity_id: opp.id,
          company_name: opp.company_name,
          role_title: opp.title,
          application_link: opp.direct_apply_url || opp.official_description_url,
          deadline: opp.deadline,
          stage: "Discovered",
          notes: opp.why_apply_caveat,
        }),
      });
    } catch {
      // already tracked
    }
    setTrackedIds((prev) => ({ ...prev, [opp.id]: true }));
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Global Intelligent Opportunity Search</h1>
        <p className="text-xs text-slate-500">
          Click any opportunity title to view full Stage 1 & Stage 2 evidence, bookmark roles, or add directly to your 11-stage Kanban board.
        </p>
      </div>

      <div className="bg-white p-4 rounded-xl border border-slate-200 grid grid-cols-1 md:grid-cols-5 gap-3">
        <div className="md:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search role, company, skill (e.g. PyTorch, LLM, Germany)..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg"
          />
        </div>
        <input
          value={country}
          onChange={(e) => setCountry(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && load()}
          placeholder="Country (e.g. Germany, India)"
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg"
        />
        <select
          value={sourceSheet}
          onChange={(e) => setSourceSheet(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Opportunity Sources</option>
          {sheets.map((s) => (
            <option key={s.sheet} value={s.sheet}>
              {s.sheet} ({s.count})
            </option>
          ))}
        </select>
        <div className="flex items-center gap-2">
          <select
            value={eligibility}
            onChange={(e) => setEligibility(e.target.value)}
            className="flex-1 px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
          >
            <option value="">All Eligibility</option>
            <option value="eligible">Eligible</option>
            <option value="unclear">Unclear / Lead</option>
            <option value="ineligible">Ineligible</option>
          </select>
          <button
            onClick={load}
            className="px-3 py-2 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 font-medium"
          >
            Search
          </button>
        </div>
        <div className="md:col-span-5 flex flex-wrap gap-5 text-xs text-slate-600">
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} />
            Verified open opportunities only
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={savedOnly} onChange={(e) => setSavedOnly(e.target.checked)} />
            Bookmarked opportunities only
          </label>
        </div>
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Scoring and filtering opportunities...</div>
      ) : (
        <div className="space-y-3">
          <div className="text-xs text-slate-500">{items.length} opportunities ranked for your profile</div>
          {items.map((o) => (
            <div key={o.id} className="bg-white p-4 rounded-xl border border-slate-200 space-y-2">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Link href={`/opportunities/${o.id}`} className="font-semibold text-sm text-blue-700 hover:underline">
                      {o.title}
                    </Link>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-100 text-slate-700">
                      {o.source_sheet}
                    </span>
                    {o.is_verified_open && (
                      <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">
                        <ShieldCheck className="w-3 h-3" /> Verified Open
                      </span>
                    )}
                    <span
                      className={`text-xs px-2 py-0.5 rounded font-medium ${
                        o.eligibility_status === "eligible"
                          ? "bg-emerald-50 text-emerald-700"
                          : o.eligibility_status === "unclear"
                          ? "bg-amber-50 text-amber-700"
                          : "bg-rose-50 text-rose-700"
                      }`}
                    >
                      {o.eligibility_status.toUpperCase()}
                    </span>
                  </div>
                  <div className="text-xs text-slate-600 mt-1">
                    <strong>{o.company_name}</strong> · {o.country} ({o.city}) · {o.work_mode} · Stipend/Funding: {o.pay_stipend}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <div className="text-right mr-1">
                    <div className="text-lg font-bold text-blue-700">{o.match_score}%</div>
                    <div className="text-[10px] text-slate-400">Match Score</div>
                  </div>
                  <button
                    onClick={() => toggleBookmark(o.id)}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50"
                    title="Bookmark"
                  >
                    {savedMap[o.id] ? (
                      <BookmarkCheck className="w-4 h-4 text-blue-600" />
                    ) : (
                      <Bookmark className="w-4 h-4 text-slate-500" />
                    )}
                  </button>
                  <button
                    onClick={() => saveToTracker(o)}
                    disabled={trackedIds[o.id]}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-medium border border-slate-200 hover:bg-slate-50 disabled:bg-emerald-50 disabled:text-emerald-700"
                  >
                    <BookmarkPlus className="w-3.5 h-3.5" />
                    {trackedIds[o.id] ? "In Kanban" : "Track"}
                  </button>
                </div>
              </div>

              <div className="text-xs text-slate-600">
                <span className="font-medium text-slate-700">Eligibility notes:</span>{" "}
                {o.eligibility_reasons.join(" ")}
              </div>

              <div className="flex flex-wrap gap-4 text-xs pt-1">
                {o.direct_apply_url.startsWith("http") && (
                  <a
                    href={o.direct_apply_url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-blue-600 hover:underline inline-flex items-center gap-1 font-medium"
                  >
                    Apply URL <ExternalLink className="w-3 h-3" />
                  </a>
                )}
                <Link href={`/opportunities/${o.id}`} className="text-slate-600 hover:underline">
                  Full Evidence & Score Breakdown
                </Link>
                <span className="text-slate-400">Deadline: {o.deadline}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
