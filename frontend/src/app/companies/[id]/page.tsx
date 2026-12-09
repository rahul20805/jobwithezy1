"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Bell, BellOff, Building2, ExternalLink, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface CompanyDetail {
  id: number;
  canonical_key: string;
  name: string;
  domain: string;
  country: string;
  hq_city: string;
  official_website: string;
  careers_page: string;
  industry: string;
  description: string;
  founding_year: string;
  company_size: string;
  company_type: string;
  funding_stage: string;
  latest_funding_notes: string;
  relevant_departments: string;
  internship_availability: string;
  entry_level_availability: string;
  remote_availability: string;
  international_eligibility: string;
  visa_sponsorship: string;
  english_environment: string;
  speculative_application: string;
  recruitment_email: string;
  source_urls: string;
  last_verification_date: string;
  verification_tier: string;
  duplicate_status: string;
  is_recently_funded: boolean;
  yc_cohort: string;
  is_following: boolean;
  sources: { source_sheet: string; source_url: string; verified_at: string }[];
  funding_rounds: { stage: string; amount_reported: string; date_checked: string; caveat: string }[];
  opportunities: { id: number; title: string; work_mode: string; is_verified_open: boolean; evidence_status: string }[];
  contacts: { id: number; contact_name: string; designation: string; public_email: string; recruitment_email: string }[];
}

export default function CompanyDetailPage() {
  const params = useParams<{ id: string }>();
  const [company, setCompany] = useState<CompanyDetail | null>(null);
  const [following, setFollowing] = useState(false);

  useEffect(() => {
    if (!params?.id) return;
    apiFetch<CompanyDetail>(`/api/companies/${params.id}`).then((d) => {
      setCompany(d);
      setFollowing(d.is_following);
    });
  }, [params?.id]);

  const toggleFollow = async () => {
    if (!company) return;
    if (following) {
      await apiFetch(`/api/companies/${company.id}/follow`, { method: "DELETE" });
      setFollowing(false);
    } else {
      await apiFetch(`/api/companies/${company.id}/follow`, { method: "POST" });
      setFollowing(true);
    }
  };

  if (!company) return <div className="text-sm text-slate-500 py-8">Loading company intelligence...</div>;

  return (
    <div className="space-y-6">
      <Link href="/companies" className="inline-flex items-center gap-1.5 text-xs text-blue-600 hover:underline">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to 1,390 Company Leads
      </Link>

      <div className="bg-white p-6 rounded-2xl border border-slate-200 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2.5 flex-wrap">
            <Building2 className="w-5 h-5 text-blue-600" />
            <h1 className="text-2xl font-bold">{company.name}</h1>
            {company.yc_cohort && <span className="px-2 py-0.5 rounded bg-orange-50 text-orange-700 text-xs">YC {company.yc_cohort}</span>}
            {company.is_recently_funded && <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 text-xs">Recently Funded</span>}
          </div>
          <p className="text-xs text-slate-600">
            {company.country} · HQ: {company.hq_city} · Industry: {company.industry} · Type: {company.company_type}
          </p>
          <p className="text-sm text-slate-700 max-w-3xl">{company.description || "Discovery lead record from Master Company Database."}</p>
        </div>

        <button
          onClick={toggleFollow}
          className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
            following ? "bg-slate-900 text-white" : "bg-blue-600 text-white hover:bg-blue-700"
          }`}
        >
          {following ? <BellOff className="w-3.5 h-3.5" /> : <Bell className="w-3.5 h-3.5" />}
          {following ? "Following (Vacancy Alerts On)" : "Follow Company"}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2 text-xs">
          <h2 className="font-semibold text-sm mb-2">Verification & Mobility Policies</h2>
          <div><strong>Verification tier:</strong> {company.verification_tier}</div>
          <div><strong>Last verified:</strong> {company.last_verification_date || "Unverified"}</div>
          <div><strong>Duplicate status:</strong> {company.duplicate_status}</div>
          <div><strong>Remote availability:</strong> {company.remote_availability}</div>
          <div><strong>International eligibility:</strong> {company.international_eligibility}</div>
          <div><strong>Visa sponsorship:</strong> {company.visa_sponsorship}</div>
          <div><strong>Funding stage:</strong> {company.funding_stage}</div>
          <div className="pt-2 flex flex-wrap gap-3">
            {company.official_website.startsWith("http") && (
              <a href={company.official_website} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline inline-flex items-center gap-1">
                Official Website <ExternalLink className="w-3 h-3" />
              </a>
            )}
            {company.careers_page.startsWith("http") && (
              <a href={company.careers_page} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline inline-flex items-center gap-1">
                Careers Page <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3 text-xs">
          <h2 className="font-semibold text-sm">Linked Opportunities ({company.opportunities.length})</h2>
          {company.opportunities.length === 0 ? (
            <p className="text-slate-500">No individual vacancy extracted yet — this organization is tracked as a discovery lead.</p>
          ) : (
            company.opportunities.map((o) => (
              <Link
                key={o.id}
                href={`/opportunities/${o.id}`}
                className="block p-3 rounded-lg border border-slate-200 hover:border-blue-300"
              >
                <div className="font-semibold text-slate-900 flex items-center gap-2">
                  {o.title}
                  {o.is_verified_open && <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />}
                </div>
                <div className="text-slate-500 mt-0.5">{o.work_mode} · {o.evidence_status}</div>
              </Link>
            ))
          )}
        </div>
      </div>

      <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-2 text-xs">
        <h2 className="font-semibold text-sm">Contacts & Source Provenance</h2>
        <div className="text-slate-600">Canonical Key: <code>{company.canonical_key}</code></div>
        {company.sources.map((s, idx) => (
          <div key={idx} className="p-2 rounded bg-slate-50 flex flex-wrap justify-between gap-2">
            <span>Sheet: {s.source_sheet} ({s.verified_at || "undated"})</span>
            <span className="text-blue-600 break-all">{s.source_url}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
