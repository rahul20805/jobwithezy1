"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Brain,
  CheckCircle2,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { apiFetch, OpportunityMatch, OverviewResponse } from "@/lib/api";

interface MLReport {
  trained_at: string;
  training_corpus: {
    companies_count: number;
    opportunities_count: number;
    tfidf_vocabulary_size: number;
    svd_dimensions: number;
    svd_explained_variance_ratio: number;
  };
  clustering_and_anomaly_detection: {
    kmeans_clusters: number;
    dbscan_dense_clusters: number;
    isolation_forest_flagged_anomalies: number;
  };
  classification_evaluation_heldout: {
    test_samples: number;
    baseline_logistic_regression: { f1: number; ndcg_at_10: number };
    random_forest_model: { f1: number; precision_at_5: number; ndcg_at_10: number; mrr: number };
  };
  ranking_regressor_heldout: { mae_points_out_of_100: number };
}

function EligibilityBadge({ status }: { status: string }) {
  if (status === "eligible") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
        <CheckCircle2 className="w-3 h-3" /> Eligible
      </span>
    );
  }
  if (status === "unclear") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-200">
        <AlertCircle className="w-3 h-3" /> Unclear / Lead
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200">
      Ineligible
    </span>
  );
}

export default function DashboardPage() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [matches, setMatches] = useState<OpportunityMatch[]>([]);
  const [mlReport, setMlReport] = useState<MLReport | null>(null);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      apiFetch<OverviewResponse>("/api/analytics/overview"),
      apiFetch<{ items: OpportunityMatch[] }>("/api/opportunities?verified_only=true&limit=8"),
      apiFetch<MLReport>("/api/ml/metrics"),
    ])
      .then(([ov, op, ml]) => {
        setOverview(ov);
        setMatches(op.items);
        setMlReport(ml);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const retrainModels = async () => {
    setTraining(true);
    try {
      const ml = await apiFetch<MLReport>("/api/ml/train", { method: "POST" });
      setMlReport(ml);
    } finally {
      setTraining(false);
    }
  };

  if (loading) {
    return <div className="text-sm text-slate-500 py-10">Loading JOBWITH EZY1 intelligence...</div>;
  }

  if (error || !overview) {
    return (
      <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-rose-700 text-sm">
        Backend connection error: {error || "Unable to load overview"}. Ensure FastAPI is running on port 8000.
      </div>
    );
  }

  const c = overview.counts;

  return (
    <div className="space-y-6">
      <div className="bg-gradient-to-r from-slate-900 via-blue-950 to-slate-900 text-white rounded-2xl p-6 shadow-sm">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-medium px-2.5 py-1 rounded-full bg-blue-500/20 text-blue-200 border border-blue-400/30 mb-3">
              <Sparkles className="w-3.5 h-3.5" /> Personalized AI Career Command Center
            </div>
            <h1 className="text-2xl font-bold tracking-tight">JOBWITH EZY1</h1>
            <p className="text-sm text-slate-300 mt-1 max-w-2xl">{overview.transparency_note}</p>
          </div>
          <div className="flex gap-2 shrink-0">
            <Link
              href="/skills"
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-medium transition"
            >
              Optimize Skill Path
            </Link>
            <Link
              href="/opportunities"
              className="px-4 py-2 rounded-lg bg-white/10 hover:bg-white/20 text-sm font-medium transition"
            >
              Explore All Roles
            </Link>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="bg-white p-4 rounded-xl border border-slate-200">
          <div className="text-xs text-slate-500">Master Discovery Leads</div>
          <div className="text-2xl font-bold mt-1">{c.master_company_leads.toLocaleString()}</div>
          <div className="text-[11px] text-slate-400 mt-1">{c.unique_company_leads} unique verified</div>
        </div>
        <div className="bg-white p-4 rounded-xl border border-emerald-200 bg-emerald-50/30">
          <div className="text-xs text-emerald-700 font-medium">Verified Open Roles</div>
          <div className="text-2xl font-bold text-emerald-800 mt-1">{c.verified_open_opportunities}</div>
          <div className="text-[11px] text-emerald-600 mt-1">Official endpoints reached</div>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200">
          <div className="text-xs text-slate-500">Signals & Future Leads</div>
          <div className="text-2xl font-bold mt-1">{c.lead_or_signal_records}</div>
          <div className="text-[11px] text-slate-400 mt-1">Hidden market, pending, funded</div>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200">
          <div className="text-xs text-slate-500">Founder & HR Outreach</div>
          <div className="text-2xl font-bold mt-1">{c.outreach_leads + c.contacts}</div>
          <div className="text-[11px] text-slate-400 mt-1">{c.country_portals} country portals</div>
        </div>
        <div className="bg-white p-4 rounded-xl border border-slate-200">
          <div className="text-xs text-slate-500">Tracked Applications</div>
          <div className="text-2xl font-bold mt-1">{c.applications_tracked}</div>
          <div className="text-[11px] text-slate-400 mt-1">{c.verification_logs} evidence logs</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-base">Top Verified Matches (Stage 1 + Stage 2 Score)</h2>
              <p className="text-xs text-slate-500">
                Ranked by S = 0.35K + 0.20R + 0.15E + 0.10L + 0.10P + 0.05F + 0.05V
              </p>
            </div>
            <Link href="/opportunities" className="text-xs text-blue-600 hover:underline flex items-center gap-1">
              View all <ArrowRight className="w-3 h-3" />
            </Link>
          </div>

          <div className="space-y-3">
            {matches.map((m) => (
              <div
                key={m.id}
                className="p-4 rounded-xl border border-slate-200 hover:border-blue-300 transition bg-slate-50/40"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm text-slate-900">{m.title}</span>
                      <EligibilityBadge status={m.eligibility_status} />
                      {m.is_verified_open && (
                        <span className="inline-flex items-center gap-1 text-[11px] px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                          <ShieldCheck className="w-3 h-3" /> Verified Endpoint
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-600 mt-1">
                      {m.company_name} · {m.country} · {m.work_mode} · {m.pay_stipend}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-lg font-bold text-blue-700">{m.match_score}%</div>
                    <div className="text-[10px] text-slate-400">Relevance S</div>
                  </div>
                </div>

                <div className="grid grid-cols-7 gap-1.5 mt-3 text-[10px] text-slate-500">
                  <div>K:{m.score_breakdown.K_technical_skills}</div>
                  <div>R:{m.score_breakdown.R_career_relevance}</div>
                  <div>E:{m.score_breakdown.E_education_experience}</div>
                  <div>L:{m.score_breakdown.L_location_preference}</div>
                  <div>P:{m.score_breakdown.P_compensation_preference}</div>
                  <div>F:{m.score_breakdown.F_listing_freshness}</div>
                  <div>V:{m.score_breakdown.V_verification_confidence}</div>
                </div>

                {m.why_apply_caveat && (
                  <p className="text-xs text-slate-600 mt-2 bg-white p-2 rounded border border-slate-100">
                    {m.why_apply_caveat}
                  </p>
                )}

                <div className="mt-2.5 flex items-center gap-3 text-xs">
                  {m.direct_apply_url && m.direct_apply_url.startsWith("http") && (
                    <a
                      href={m.direct_apply_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-blue-600 hover:underline inline-flex items-center gap-1 font-medium"
                    >
                      Direct Application <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  <span className="text-slate-400">Deadline: {m.deadline}</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5">
            <h2 className="font-semibold text-base mb-3">Top Countries (1,390 Leads)</h2>
            <div className="space-y-2">
              {overview.top_countries.slice(0, 8).map((item) => (
                <div key={item.country} className="flex items-center justify-between text-xs">
                  <span className="text-slate-700 font-medium">{item.country}</span>
                  <div className="flex items-center gap-2">
                    <div className="w-24 h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-blue-600 rounded-full"
                        style={{
                          width: `${Math.min(100, (item.count / Math.max(1, overview.top_countries[0].count)) * 100)}%`,
                        }}
                      />
                    </div>
                    <span className="w-8 text-right text-slate-500">{item.count}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5">
            <h2 className="font-semibold text-base mb-3">Verification Tier Breakdown</h2>
            <div className="space-y-2">
              {overview.verification_tiers.map((t) => (
                <div key={t.tier} className="flex items-start justify-between gap-2 text-xs border-b border-slate-100 pb-1.5">
                  <span className="text-slate-600">{t.tier}</span>
                  <span className="font-semibold text-slate-800 shrink-0">{t.count}</span>
                </div>
              ))}
            </div>
          </div>

          {mlReport && (
            <div className="bg-white rounded-xl border border-blue-200 p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold text-sm flex items-center gap-1.5 text-blue-900">
                  <Brain className="w-4 h-4 text-blue-600" /> Trained ML Engine (Held-Out Eval)
                </h2>
                <button
                  onClick={retrainModels}
                  disabled={training}
                  className="px-2.5 py-1 rounded bg-blue-50 text-blue-700 hover:bg-blue-100 text-[11px] font-medium inline-flex items-center gap-1"
                >
                  <RefreshCw className={`w-3 h-3 ${training ? "animate-spin" : ""}`} />
                  {training ? "Training..." : "Retrain"}
                </button>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2 rounded bg-slate-50">
                  <div className="text-slate-500">RF NDCG@10</div>
                  <div className="font-bold text-slate-900">
                    {mlReport.classification_evaluation_heldout.random_forest_model.ndcg_at_10}
                  </div>
                </div>
                <div className="p-2 rounded bg-slate-50">
                  <div className="text-slate-500">RF Precision@5</div>
                  <div className="font-bold text-slate-900">
                    {mlReport.classification_evaluation_heldout.random_forest_model.precision_at_5}
                  </div>
                </div>
                <div className="p-2 rounded bg-slate-50">
                  <div className="text-slate-500">RF F1 (vs LR {mlReport.classification_evaluation_heldout.baseline_logistic_regression.f1})</div>
                  <div className="font-bold text-emerald-700">
                    {mlReport.classification_evaluation_heldout.random_forest_model.f1}
                  </div>
                </div>
                <div className="p-2 rounded bg-slate-50">
                  <div className="text-slate-500">SVD / Vocab</div>
                  <div className="font-bold text-slate-900">
                    {mlReport.training_corpus.svd_dimensions}d / {mlReport.training_corpus.tfidf_vocabulary_size}
                  </div>
                </div>
              </div>
              <div className="text-[11px] text-slate-500">
                Clusters: {mlReport.clustering_and_anomaly_detection.kmeans_clusters} KMeans ·{" "}
                {mlReport.clustering_and_anomaly_detection.dbscan_dense_clusters} DBSCAN ·{" "}
                {mlReport.clustering_and_anomaly_detection.isolation_forest_flagged_anomalies} IsolationForest anomalies ·{" "}
                GBR MAE {mlReport.ranking_regressor_heldout.mae_points_out_of_100}/100
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
