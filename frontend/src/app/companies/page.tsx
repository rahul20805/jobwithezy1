"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ExternalLink, GitCompare, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CompanyItem {
  id: number;
  name: string;
  country: string;
  hq_city: string;
  official_website: string;
  careers_page: string;
  industry: string;
  description: string;
  company_type: string;
  funding_stage: string;
  verification_tier: string;
  duplicate_status: string;
  last_verification_date: string;
  source_urls: string;
  is_recently_funded: boolean;
  yc_cohort: string;
}

interface CompareItem {
  id: number;
  name: string;
  country: string;
  industry: string;
  company_type: string;
  funding_stage: string;
  remote_availability: string;
  visa_sponsorship: string;
  verification_tier: string;
  opportunities_count: number;
}

export default function CompaniesPage() {
  const [items, setItems] = useState<CompanyItem[]>([]);
  const [countries, setCountries] = useState<string[]>([]);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState("");
  const [country, setCountry] = useState("");
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [compared, setCompared] = useState<CompareItem[]>([]);
  const limit = 30;

  const load = (nextOffset = offset) => {
    setLoading(true);
    const params = new URLSearchParams({ limit: String(limit), offset: String(nextOffset) });
    if (q) params.set("q", q);
    if (country) params.set("country", country);

    apiFetch<{ total: number; countries: string[]; items: CompanyItem[] }>(
      `/api/companies?${params.toString()}`
    )
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
        if (res.countries?.length) setCountries(res.countries);
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [country]);

  const toggleCompare = (id: number) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  const runCompare = async () => {
    if (compareIds.length < 2) return;
    const res = await apiFetch<{ items: CompareItem[] }>(`/api/companies/compare?ids=${compareIds.join(",")}`);
    setCompared(res.items);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">Global Company Explorer (1,390 Master Leads)</h1>
          <p className="text-xs text-slate-500">
            Click any company for its full profile, follow for vacancy alerts, or select 2–4 companies to compare side-by-side.
          </p>
        </div>
        {compareIds.length >= 2 && (
          <button
            onClick={runCompare}
            className="px-3 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium inline-flex items-center gap-1.5"
          >
            <GitCompare className="w-3.5 h-3.5" /> Compare Selected ({compareIds.length})
          </button>
        )}
      </div>

      {compared.length > 0 && (
        <div className="bg-white p-4 rounded-xl border border-blue-200 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm text-blue-900">Side-by-Side Company Comparison</h2>
            <button onClick={() => setCompared([])} className="text-xs text-slate-500 hover:underline">Close</button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
            {compared.map((c) => (
              <div key={c.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
                <div className="font-bold text-sm">{c.name}</div>
                <div>Country: {c.country}</div>
                <div>Industry: {c.industry}</div>
                <div>Funding: {c.funding_stage}</div>
                <div>Remote: {c.remote_availability}</div>
                <div>Visa: {c.visa_sponsorship}</div>
                <div>Linked Opps: {c.opportunities_count}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3">
        <div className="flex-1 min-w-[240px] relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                setOffset(0);
                load(0);
              }
            }}
            placeholder="Search company, industry, or keyword..."
            className="w-full pl-9 pr-3 py-2 text-sm border border-slate-200 rounded-lg"
          />
        </div>
        <select
          value={country}
          onChange={(e) => {
            setCountry(e.target.value);
            setOffset(0);
          }}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white"
        >
          <option value="">All Countries</option>
          {countries.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button
          onClick={() => {
            setOffset(0);
            load(0);
          }}
          className="px-4 py-2 bg-blue-600 text-white text-sm rounded-lg font-medium hover:bg-blue-700"
        >
          Filter
        </button>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between text-xs text-slate-500">
          <span>
            Showing {items.length} of {total.toLocaleString()} leads
          </span>
          <div className="flex gap-2">
            <button
              disabled={offset === 0}
              onClick={() => {
                const next = Math.max(0, offset - limit);
                setOffset(next);
                load(next);
              }}
              className="px-2.5 py-1 rounded border border-slate-200 disabled:opacity-40"
            >
              Prev
            </button>
            <button
              disabled={offset + limit >= total}
              onClick={() => {
                const next = offset + limit;
                setOffset(next);
                load(next);
              }}
              className="px-2.5 py-1 rounded border border-slate-200 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>

        {loading ? (
          <div className="p-6 text-sm text-slate-500">Loading companies...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
                <tr>
                  <th className="py-2.5 px-3 font-semibold">Cmp</th>
                  <th className="py-2.5 px-4 font-semibold">Company</th>
                  <th className="py-2.5 px-4 font-semibold">Country</th>
                  <th className="py-2.5 px-4 font-semibold">Industry & Signals</th>
                  <th className="py-2.5 px-4 font-semibold">Verification Tier</th>
                  <th className="py-2.5 px-4 font-semibold">Dedupe</th>
                  <th className="py-2.5 px-4 font-semibold">Links</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="py-2.5 px-3">
                      <input
                        type="checkbox"
                        checked={compareIds.includes(c.id)}
                        onChange={() => toggleCompare(c.id)}
                      />
                    </td>
                    <td className="py-2.5 px-4">
                      <Link href={`/companies/${c.id}`} className="font-semibold text-blue-700 hover:underline">
                        {c.name}
                      </Link>
                      {c.description && <div className="text-[11px] text-slate-500 line-clamp-1">{c.description}</div>}
                    </td>
                    <td className="py-2.5 px-4 text-slate-700">{c.country}</td>
                    <td className="py-2.5 px-4">
                      <div>{c.industry}</div>
                      <div className="flex gap-1 mt-0.5 flex-wrap">
                        {c.yc_cohort && (
                          <span className="px-1.5 py-0.5 rounded bg-orange-50 text-orange-700 text-[10px]">
                            YC {c.yc_cohort}
                          </span>
                        )}
                        {c.is_recently_funded && (
                          <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 text-[10px]">
                            Recently Funded
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-4 text-slate-600 max-w-xs">{c.verification_tier}</td>
                    <td className="py-2.5 px-4">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] ${
                          c.duplicate_status.toLowerCase() === "unique"
                            ? "bg-slate-100 text-slate-700"
                            : "bg-amber-50 text-amber-700"
                        }`}
                      >
                        {c.duplicate_status}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 space-x-2 whitespace-nowrap">
                      {c.careers_page.startsWith("http") && (
                        <a
                          href={c.careers_page}
                          target="_blank"
                          rel="noreferrer"
                          className="text-blue-600 hover:underline inline-flex items-center gap-0.5"
                        >
                          Careers <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                      {c.source_urls.startsWith("http") && (
                        <a
                          href={c.source_urls.split(/[;\s]+/)[0]}
                          target="_blank"
                          rel="noreferrer"
                          className="text-slate-600 hover:underline inline-flex items-center gap-0.5"
                        >
                          Source <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
