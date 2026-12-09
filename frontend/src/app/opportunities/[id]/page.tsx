"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Bookmark, BookmarkCheck, BookmarkPlus, ExternalLink, ShieldCheck } from "lucide-react";
import { apiFetch, OpportunityMatch } from "@/lib/api";

interface OpportunityDetail extends OpportunityMatch {
  is_saved: boolean;
  company_id: number | null;
  posting_date: string;
  start_date: string;
  experience_requirement: string;
  language: string;
  priority: string;
}

export default function OpportunityDetailPage() {
  const params = useParams<{ id: string }>();
  const [opp, setOpp] = useState<OpportunityDetail | null>(null);
  const [saved, setSaved] = useState(false);
  const [tracked, setTracked] = useState(false);

  useEffect(() => {
    if (!params?.id) return;
    apiFetch<OpportunityDetail>(`/api/opportunities/${params.id}`).then((d) => {
      setOpp(d);
      setSaved(d.is_saved);
    });
  }, [params?.id]);

  const toggleSave = async () => {
    if (!opp) return;
    if (saved) {
      await apiFetch(`/api/opportunities/${opp.id}/save`, { method: "DELETE" });
      setSaved(false);
    } else {
      await apiFetch(`/api/opportunities/${opp.id}/save`, { method: "POST" });
      setSaved(true);
    }
  };

  const addToTracker = async () => {
    if (!opp) return;
    try {
      await apiFetch("/api/applications", {
        method: "POST",
        body: JSON.stringify({
          opportunity_id: opp.id,
          company_name: opp.company_name,
          role_title: opp.title,
          application_link: opp.direct_apply_url || opp.official_description_url,
          deadline: opp.deadline,
          stage: "Saved",
          notes: opp.why_apply_caveat,
        }),
      });
    } catch {
      // already tracked
    }
    setTracked(true);
  };

  if (!opp) return <div className="text-sm text-slate-500 py-8">Loading opportunity details...</div>;

  const bd = opp.score_breakdown;

  return (
    <div className="space-y-6">
      <Link href="/opportunities" className="inline-flex items-center gap-1.5 text-xs text-blue-600 hover:underline">
        <ArrowLeft className="w-3.5 h-3.5" /> Back to Opportunity Finder
      </Link>

      <div className="bg-white p-6 rounded-2xl border border-slate-200 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-2xl font-bold">{opp.title}</h1>
              {opp.is_verified_open && (
                <span className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                  <ShieldCheck className="w-3.5 h-3.5" /> Verified Active
                </span>
              )}
              <span className="text-xs px-2.5 py-1 rounded-full bg-slate-100 text-slate-700">{opp.source_sheet}</span>
            </div>
            <div className="text-sm text-slate-600 mt-1">
              {opp.company_id ? (
                <Link href={`/companies/${opp.company_id}`} className="text-blue-600 hover:underline font-medium">
                  {opp.company_name}
                </Link>
              ) : (
                <strong>{opp.company_name}</strong>
              )}{" "}
              · {opp.country} ({opp.city}) · {opp.work_mode}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={toggleSave}
              className="px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium inline-flex items-center gap-1.5 hover:bg-slate-50"
            >
              {saved ? <BookmarkCheck className="w-4 h-4 text-blue-600" /> : <Bookmark className="w-4 h-4" />}
              {saved ? "Bookmarked" : "Bookmark"}
            </button>
            <button
              onClick={addToTracker}
              className="px-3 py-2 rounded-lg border border-slate-200 text-xs font-medium inline-flex items-center gap-1.5 hover:bg-slate-50"
            >
              <BookmarkPlus className="w-4 h-4" />
              {tracked ? "In Kanban CRM" : "Add to Kanban"}
            </button>
            {opp.direct_apply_url.startsWith("http") && (
              <a
                href={opp.direct_apply_url}
                target="_blank"
                rel="noreferrer"
                className="px-4 py-2 rounded-lg bg-blue-600 text-white text-xs font-medium inline-flex items-center gap-1.5 hover:bg-blue-700"
              >
                Official Application Form <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2 text-xs">
          <div className="space-y-2 p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="font-semibold text-sm">Stage 1 Eligibility & Evidence</div>
            <div><strong>Eligibility:</strong> {opp.eligibility_status.toUpperCase()}</div>
            <div><strong>Reasons:</strong> {opp.eligibility_reasons.join(" ")}</div>
            <div><strong>Apply from India:</strong> {opp.apply_from_india}</div>
            <div><strong>Before graduation:</strong> {opp.before_graduation}</div>
            <div><strong>Visa / relocation:</strong> {opp.visa_relocation}</div>
            <div><strong>Deadline:</strong> {opp.deadline} · <strong>Stipend:</strong> {opp.pay_stipend}</div>
            <div><strong>Evidence status:</strong> {opp.evidence_status} ({opp.checked_date})</div>
          </div>

          <div className="space-y-2 p-4 rounded-xl bg-slate-50 border border-slate-200">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-sm">Stage 2 Personalized Score</span>
              <span className="text-lg font-bold text-blue-700">{opp.match_score}%</span>
            </div>
            {[
              ["Technical Skills (35%)", bd.K_technical_skills],
              ["Career Relevance (20%)", bd.R_career_relevance],
              ["Education & Exp (15%)", bd.E_education_experience],
              ["Location Preference (10%)", bd.L_location_preference],
              ["Compensation (10%)", bd.P_compensation_preference],
              ["Freshness (5%)", bd.F_listing_freshness],
              ["Verification Confidence (5%)", bd.V_verification_confidence],
            ].map(([label, val]) => (
              <div key={String(label)} className="space-y-0.5">
                <div className="flex justify-between text-[11px]">
                  <span>{label}</span>
                  <span className="font-semibold">{val}%</span>
                </div>
                <div className="h-1.5 bg-slate-200 rounded-full overflow-hidden">
                  <div className="h-full bg-blue-600 rounded-full" style={{ width: `${val}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>

        {opp.missing_skills.length > 0 && (
          <div className="text-xs flex flex-wrap items-center gap-2">
            <span className="font-semibold text-slate-700">Missing skills:</span>
            {opp.missing_skills.map((s) => (
              <span key={s} className="px-2 py-0.5 rounded bg-rose-50 text-rose-700">{s}</span>
            ))}
          </div>
        )}

        {opp.why_apply_caveat && (
          <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900">
            <strong>Researcher Note / Caveat:</strong> {opp.why_apply_caveat}
          </div>
        )}
      </div>
    </div>
  );
}
