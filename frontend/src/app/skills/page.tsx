"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Cpu, FileText, Save, Sliders } from "lucide-react";
import { apiFetch, CandidateProfile } from "@/lib/api";

interface RoadmapStep {
  step: number;
  id: string;
  title: string;
  skill_unlocked: string;
  hours: number;
  career_benefit: number;
  market_demand_mentions?: number;
  prereqs: string[];
  milestone: string;
}

interface OptimizeResult {
  target_role: string;
  total_budget_hours: number;
  allocated_hours: number;
  total_career_benefit: number;
  projected_match_boost: number;
  mastered_modules: string[];
  selected_roadmap: RoadmapStep[];
  optimization_method: string;
}

interface ResumeAnalysisResult {
  comparison_source?: string;
  extracted_skills: string[];
  matched_skills: string[];
  missing_skills: string[];
  top_jd_keywords: string[];
  skill_coverage_pct: number;
  semantic_similarity_pct: number;
  overall_readiness_score: number;
  tailoring_suggestions: string[];
  integrity_note: string;
}

export default function SkillsPage() {
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [savedMsg, setSavedMsg] = useState("");
  const [dailyHours, setDailyHours] = useState(2.5);
  const [weeks, setWeeks] = useState(4);
  const [targetRole, setTargetRole] = useState("AI / ML Engineer");
  const [roadmap, setRoadmap] = useState<OptimizeResult | null>(null);

  const [resumeText, setResumeText] = useState("");
  const [jdText, setJdText] = useState("");
  const [uploadStatus, setUploadStatus] = useState("");
  const [cvResult, setCvResult] = useState<ResumeAnalysisResult | null>(null);

  useEffect(() => {
    apiFetch<CandidateProfile>("/api/profile").then((p) => {
      setProfile(p);
      setDailyHours(p.daily_learning_hours);
      setResumeText(p.resume_text || "");
      runOptimize(p.daily_learning_hours, 4, p.skills_csv.split(",").map((s) => s.trim()));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const saveProfile = async () => {
    if (!profile) return;
    const updated = await apiFetch<CandidateProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(profile),
    });
    setProfile(updated);
    setSavedMsg("Profile saved & opportunity rankings updated!");
    setTimeout(() => setSavedMsg(""), 3000);
  };

  const runOptimize = async (hrs = dailyHours, wks = weeks, skills?: string[]) => {
    const res = await apiFetch<OptimizeResult>("/api/roadmap/optimize", {
      method: "POST",
      body: JSON.stringify({
        target_role: targetRole,
        daily_hours: hrs,
        weeks: wks,
        current_skills:
          skills || (profile ? profile.skills_csv.split(",").map((s) => s.trim()) : []),
      }),
    });
    setRoadmap(res);
  };

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadStatus("Uploading & parsing résumé...");
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await apiFetch<{
        filename: string;
        sha256_hash: string;
        text_extracted: boolean;
        extracted_text?: string;
        saved_to_account?: boolean;
      }>("/api/resumes/upload", { method: "POST", body: form });
      const modeMsg = res.saved_to_account
        ? "Saved to your account."
        : "Parsed in session (sign in to save privately).";
      setUploadStatus(`Uploaded ${res.filename} (SHA-256: ${res.sha256_hash.slice(0, 12)}...) · ${modeMsg}`);
      if (res.text_extracted && res.extracted_text) {
        setResumeText(res.extracted_text);
        if (res.extracted_text.trim().length >= 20) {
          const analysis = await apiFetch<ResumeAnalysisResult>("/api/resume/analyze", {
            method: "POST",
            body: JSON.stringify({
              resume_text: res.extracted_text,
              target_role: profile?.preferred_domain || "AI / Machine Learning Intern",
              job_description: jdText,
            }),
          });
          setCvResult(analysis);
        }
      }
    } catch (err) {
      setUploadStatus((err as Error).message);
    }
  };

  const runResumeAnalysis = async () => {
    const res = await apiFetch<ResumeAnalysisResult>("/api/resume/analyze", {
      method: "POST",
      body: JSON.stringify({
        resume_text: resumeText,
        target_role: "AI / Machine Learning Intern",
        job_description: jdText,
      }),
    });
    setCvResult(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold">Profile, AI Résumé Analyzer & MILP Skill Optimizer</h1>
        <p className="text-xs text-slate-500">
          Configure your onboarding profile, audit your résumé against job requirements without inventing claims, and compute a mathematically optimal learning path.
        </p>
      </div>

      {profile && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <Sliders className="w-4 h-4 text-blue-600" /> Candidate Onboarding Configuration
            </h2>
            {savedMsg && <span className="text-xs text-emerald-600 font-medium">{savedMsg}</span>}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-slate-600 font-medium">Career Level</span>
              <select
                value={profile.career_level}
                onChange={(e) => setProfile({ ...profile, career_level: e.target.value })}
                className="w-full p-2 border border-slate-200 rounded-lg bg-white"
              >
                <option>Undergraduate</option>
                <option>Postgraduate</option>
                <option>Fresher</option>
                <option>Experienced professional</option>
                <option>Researcher</option>
                <option>Career switcher</option>
              </select>
            </label>
            <label className="space-y-1">
              <span className="text-slate-600 font-medium">Preferred Domain</span>
              <input
                value={profile.preferred_domain}
                onChange={(e) => setProfile({ ...profile, preferred_domain: e.target.value })}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600 font-medium">Country of Residence</span>
              <input
                value={profile.country_of_residence}
                onChange={(e) => setProfile({ ...profile, country_of_residence: e.target.value })}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
            <label className="space-y-1 md:col-span-2">
              <span className="text-slate-600 font-medium">Technical Skills (comma-separated)</span>
              <input
                value={profile.skills_csv}
                onChange={(e) => setProfile({ ...profile, skills_csv: e.target.value })}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600 font-medium">Work Preference</span>
              <select
                value={profile.work_preference}
                onChange={(e) => setProfile({ ...profile, work_preference: e.target.value })}
                className="w-full p-2 border border-slate-200 rounded-lg bg-white"
              >
                <option>Remote worldwide</option>
                <option>International relocation</option>
                <option>Domestic opportunities</option>
                <option>Hybrid</option>
                <option>Any eligible opportunity</option>
              </select>
            </label>
          </div>
          <button
            onClick={saveProfile}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1.5 hover:bg-blue-700"
          >
            <Save className="w-3.5 h-3.5" /> Save Profile & Re-rank Jobs
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <Cpu className="w-4 h-4 text-blue-600" /> MILP Skill-to-Career Optimizer
          </h2>
          <p className="text-xs text-slate-500">
            Solves max &Sigma; w<sub>j</sub>x<sub>j</sub> subject to &Sigma; t<sub>j</sub>x<sub>j</sub> &le; T with prerequisite DAG constraints & topological sorting.
          </p>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <label className="space-y-1">
              <span className="text-slate-600">Target Role</span>
              <input
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Daily Hours</span>
              <input
                type="number"
                step="0.5"
                min="0.5"
                max="10"
                value={dailyHours}
                onChange={(e) => setDailyHours(Number(e.target.value))}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
            <label className="space-y-1">
              <span className="text-slate-600">Horizon (Weeks)</span>
              <input
                type="number"
                min="1"
                max="16"
                value={weeks}
                onChange={(e) => setWeeks(Number(e.target.value))}
                className="w-full p-2 border border-slate-200 rounded-lg"
              />
            </label>
          </div>
          <button
            onClick={() => runOptimize(dailyHours, weeks)}
            className="px-4 py-2 bg-slate-900 text-white rounded-lg text-xs font-medium hover:bg-slate-800"
          >
            Solve Optimal Learning Schedule
          </button>

          {roadmap && (
            <div className="space-y-3 pt-2">
              <div className="grid grid-cols-3 gap-2 text-center bg-slate-50 p-3 rounded-lg text-xs">
                <div>
                  <div className="text-slate-500">Time Budget T</div>
                  <div className="font-bold text-sm">{roadmap.allocated_hours} / {roadmap.total_budget_hours}h</div>
                </div>
                <div>
                  <div className="text-slate-500">Career Value</div>
                  <div className="font-bold text-sm">{roadmap.total_career_benefit} pts</div>
                </div>
                <div>
                  <div className="text-slate-500">Est. Score Boost</div>
                  <div className="font-bold text-sm text-emerald-700">+{roadmap.projected_match_boost}%</div>
                </div>
              </div>
              <div className="space-y-2">
                {roadmap.selected_roadmap.map((step) => (
                  <div key={step.id} className="p-3 rounded-lg border border-slate-200 text-xs">
                    <div className="flex items-center justify-between font-semibold">
                      <span>
                        Step {step.step}: {step.title}
                      </span>
                      <span className="text-blue-600">
                        {step.hours}h · {step.market_demand_mentions ?? 0} DB mentions
                      </span>
                    </div>
                    <div className="text-slate-500 mt-1">{step.milestone}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
          <h2 className="font-semibold text-sm flex items-center gap-2">
            <FileText className="w-4 h-4 text-blue-600" /> AI Résumé Analyzer & Gap Audit
          </h2>
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs bg-slate-50 p-2.5 rounded-lg border border-slate-200">
            <span className="text-slate-600">Upload résumé (.txt, .md, .pdf, .docx — works immediately):</span>
            <input type="file" accept=".txt,.md,.pdf,.docx" onChange={handleResumeUpload} className="text-xs" />
            {uploadStatus && <span className="w-full text-[11px] text-blue-700">{uploadStatus}</span>}
          </div>
          <textarea
            rows={5}
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            placeholder="Paste your résumé text here..."
            className="w-full p-2.5 text-xs border border-slate-200 rounded-lg"
          />
          <textarea
            rows={3}
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="Optional: paste a specific job description to compare keywords..."
            className="w-full p-2.5 text-xs border border-slate-200 rounded-lg"
          />
          <button
            onClick={runResumeAnalysis}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg text-xs font-medium hover:bg-blue-700"
          >
            Analyze Résumé
          </button>

          {cvResult && (
            <div className="space-y-3 text-xs pt-2">
              <div className="flex items-center justify-between p-3 rounded-lg bg-blue-50 text-blue-900">
                <div>
                  <div className="font-medium">Readiness Score</div>
                  {cvResult.comparison_source && (
                    <div className="text-[11px] text-blue-700">{cvResult.comparison_source}</div>
                  )}
                </div>
                <span className="text-lg font-bold">{cvResult.overall_readiness_score}%</span>
              </div>
              <div>
                <div className="font-semibold text-slate-700 mb-1">Matched Skills</div>
                <div className="flex flex-wrap gap-1.5">
                  {cvResult.matched_skills.map((s) => (
                    <span key={s} className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 inline-flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" /> {s}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <div className="font-semibold text-slate-700 mb-1">Missing Keywords</div>
                <div className="flex flex-wrap gap-1.5">
                  {cvResult.missing_skills.map((s) => (
                    <span key={s} className="px-2 py-0.5 rounded bg-rose-50 text-rose-700">
                      {s}
                    </span>
                  ))}
                </div>
              </div>
              <div className="space-y-1 bg-slate-50 p-3 rounded-lg">
                {cvResult.tailoring_suggestions.map((sg, i) => (
                  <p key={i} className="text-slate-700">• {sg}</p>
                ))}
                <p className="text-[11px] text-slate-400 pt-1">{cvResult.integrity_note}</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
