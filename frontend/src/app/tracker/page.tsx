"use client";

import { useEffect, useState } from "react";
import { Columns3, ExternalLink, List, MessageSquare, Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

const KANBAN_STAGES = [
  "Discovered",
  "Saved",
  "Preparing application",
  "Applied",
  "Recruiter contacted",
  "Follow-up scheduled",
  "Assessment",
  "Interview",
  "Offer",
  "Rejected",
  "Withdrawn",
];

interface AppRecord {
  id: number;
  company_name: string;
  role_title: string;
  application_link: string;
  deadline: string;
  follow_up_date: string;
  stage: string;
  interview_status: string;
  notes: string;
}

interface AnalyticsData {
  total_tracked: number;
  submitted_count: number;
  response_rate_pct: number;
  interview_rate_pct: number;
  offers_count: number;
}

interface InterviewQuestion {
  id: string;
  type: string;
  question: string;
  expected_concepts: string[];
}

export default function TrackerAndInterviewPage() {
  const [apps, setApps] = useState<AppRecord[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [viewMode, setViewMode] = useState<"kanban" | "list">("kanban");
  const [newCompany, setNewCompany] = useState("");
  const [newRole, setNewRole] = useState("");
  const [domain, setDomain] = useState("AI / Machine Learning");
  const [interviewCompany, setInterviewCompany] = useState("");
  const [questions, setQuestions] = useState<InterviewQuestion[]>([]);
  const [activeQ, setActiveQ] = useState<InterviewQuestion | null>(null);
  const [answer, setAnswer] = useState("");
  const [evalResult, setEvalResult] = useState<{
    score: number;
    verdict: string;
    feedback: string[];
  } | null>(null);

  const loadApps = () => {
    Promise.all([
      apiFetch<{ items: AppRecord[] }>("/api/applications"),
      apiFetch<AnalyticsData>("/api/applications/analytics"),
    ]).then(([res, an]) => {
      setApps(res.items);
      setAnalytics(an);
    });
  };

  useEffect(() => {
    loadApps();
    startMock("AI / Machine Learning");
  }, []);

  const addApplication = async () => {
    if (!newCompany.trim() || !newRole.trim()) return;
    await apiFetch("/api/applications", {
      method: "POST",
      body: JSON.stringify({ company_name: newCompany, role_title: newRole, stage: "Discovered" }),
    });
    setNewCompany("");
    setNewRole("");
    loadApps();
  };

  const updateStage = async (id: number, stage: string) => {
    await apiFetch(`/api/applications/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ stage }),
    });
    loadApps();
  };

  const deleteApp = async (id: number) => {
    await apiFetch(`/api/applications/${id}`, { method: "DELETE" });
    loadApps();
  };

  const startMock = async (dom = domain, comp = interviewCompany) => {
    const res = await apiFetch<{ questions: InterviewQuestion[] }>("/api/interview/session", {
      method: "POST",
      body: JSON.stringify({ domain: dom, company_name: comp }),
    });
    setQuestions(res.questions);
    setActiveQ(res.questions[0] || null);
    setEvalResult(null);
    setAnswer("");
  };

  const submitAnswer = async () => {
    if (!activeQ || !answer.trim()) return;
    const res = await apiFetch<{ score: number; verdict: string; feedback: string[] }>(
      "/api/interview/evaluate",
      {
        method: "POST",
        body: JSON.stringify({
          question: activeQ.question,
          answer,
          domain,
          expected_concepts: activeQ.expected_concepts,
        }),
      }
    );
    setEvalResult(res);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold">11-Stage Kanban Application Tracker & Interview Lab</h1>
          <p className="text-xs text-slate-500">
            Track every opportunity from discovery through offer, analyze response rates, and practice technical interviews.
          </p>
        </div>
        <div className="flex gap-2 text-xs">
          <button
            onClick={() => setViewMode("kanban")}
            className={`px-3 py-1.5 rounded-lg inline-flex items-center gap-1 font-medium ${
              viewMode === "kanban" ? "bg-blue-600 text-white" : "bg-white border border-slate-200"
            }`}
          >
            <Columns3 className="w-3.5 h-3.5" /> Kanban Board
          </button>
          <button
            onClick={() => setViewMode("list")}
            className={`px-3 py-1.5 rounded-lg inline-flex items-center gap-1 font-medium ${
              viewMode === "list" ? "bg-blue-600 text-white" : "bg-white border border-slate-200"
            }`}
          >
            <List className="w-3.5 h-3.5" /> List View
          </button>
        </div>
      </div>

      {analytics && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <div className="text-slate-500">Total Tracked</div>
            <div className="text-xl font-bold">{analytics.total_tracked}</div>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <div className="text-slate-500">Submitted / Active</div>
            <div className="text-xl font-bold">{analytics.submitted_count}</div>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <div className="text-slate-500">Response Rate</div>
            <div className="text-xl font-bold text-blue-700">{analytics.response_rate_pct}%</div>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <div className="text-slate-500">Interview Rate</div>
            <div className="text-xl font-bold text-emerald-700">{analytics.interview_rate_pct}%</div>
          </div>
          <div className="bg-white p-3.5 rounded-xl border border-slate-200">
            <div className="text-slate-500">Offers</div>
            <div className="text-xl font-bold">{analytics.offers_count}</div>
          </div>
        </div>
      )}

      <div className="bg-white p-3 rounded-xl border border-slate-200 flex flex-wrap gap-2">
        <input
          value={newCompany}
          onChange={(e) => setNewCompany(e.target.value)}
          placeholder="Company name"
          className="flex-1 min-w-[180px] px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
        />
        <input
          value={newRole}
          onChange={(e) => setNewRole(e.target.value)}
          placeholder="Role title"
          className="flex-1 min-w-[200px] px-3 py-1.5 text-xs border border-slate-200 rounded-lg"
        />
        <button
          onClick={addApplication}
          className="px-3 py-1.5 bg-blue-600 text-white rounded-lg text-xs font-medium inline-flex items-center gap-1 hover:bg-blue-700"
        >
          <Plus className="w-3.5 h-3.5" /> Add to Kanban
        </button>
      </div>

      {viewMode === "kanban" ? (
        <div className="overflow-x-auto pb-3">
          <div className="flex gap-3 min-w-max">
            {KANBAN_STAGES.map((stage) => {
              const colApps = apps.filter((a) => a.stage === stage);
              return (
                <div key={stage} className="w-64 shrink-0 bg-slate-100/80 rounded-xl p-3 border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between text-xs font-semibold text-slate-700">
                    <span>{stage}</span>
                    <span className="px-1.5 py-0.5 rounded bg-white text-slate-600">{colApps.length}</span>
                  </div>
                  <div className="space-y-2">
                    {colApps.map((a) => (
                      <div key={a.id} className="bg-white p-3 rounded-lg border border-slate-200 shadow-sm space-y-2 text-xs">
                        <div className="font-semibold text-slate-900">{a.company_name}</div>
                        <div className="text-slate-600">{a.role_title}</div>
                        <div className="text-[11px] text-slate-400">Deadline: {a.deadline || "N/A"}</div>
                        <div className="flex items-center justify-between gap-1 pt-1">
                          <select
                            value={a.stage}
                            onChange={(e) => updateStage(a.id, e.target.value)}
                            className="flex-1 px-1.5 py-1 text-[11px] border border-slate-200 rounded bg-slate-50"
                          >
                            {KANBAN_STAGES.map((s) => (
                              <option key={s}>{s}</option>
                            ))}
                          </select>
                          <button onClick={() => deleteApp(a.id)} className="p-1 text-slate-400 hover:text-rose-600">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="space-y-2.5">
          {apps.map((a) => (
            <div key={a.id} className="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0 flex-1">
                <div className="font-semibold text-sm">{a.company_name} — {a.role_title}</div>
                <div className="text-xs text-slate-500 mt-0.5">Deadline: {a.deadline || "N/A"}</div>
                {a.application_link?.startsWith("http") && (
                  <a href={a.application_link} target="_blank" rel="noreferrer" className="text-xs text-blue-600 hover:underline inline-flex items-center gap-0.5 mt-1">
                    Application Portal <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={a.stage}
                  onChange={(e) => updateStage(a.id, e.target.value)}
                  className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg bg-slate-50"
                >
                  {KANBAN_STAGES.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
                <button onClick={() => deleteApp(a.id)} className="p-1.5 text-slate-400 hover:text-rose-600">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-blue-600" />
            <h2 className="font-semibold text-sm">AI Interview Simulator</h2>
          </div>
          <div className="flex items-center gap-2 flex-wrap">
            <input
              value={interviewCompany}
              onChange={(e) => setInterviewCompany(e.target.value)}
              placeholder="Optional company (e.g. Caveman, Max Planck)"
              className="px-2.5 py-1.5 text-xs border border-slate-200 rounded-lg"
            />
            <select
              value={domain}
              onChange={(e) => {
                setDomain(e.target.value);
                startMock(e.target.value, interviewCompany);
              }}
              className="p-2 text-xs border border-slate-200 rounded-lg bg-white"
            >
              <option>AI / Machine Learning</option>
              <option>Software Engineering</option>
              <option>Research</option>
            </select>
            <button
              onClick={() => startMock(domain, interviewCompany)}
              className="px-3 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-medium hover:bg-blue-700"
            >
              Generate
            </button>
          </div>
        </div>

        {questions.length > 0 && (
          <div className="flex gap-1.5 flex-wrap">
            {questions.map((q, idx) => (
              <button
                key={q.id}
                onClick={() => {
                  setActiveQ(q);
                  setEvalResult(null);
                }}
                className={`px-2.5 py-1 rounded text-xs ${
                  activeQ?.id === q.id ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"
                }`}
              >
                Q{idx + 1} ({q.type})
              </button>
            ))}
          </div>
        )}

        {activeQ && (
          <div className="space-y-3">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs font-medium text-slate-800">
              {activeQ.question}
            </div>
            <textarea
              rows={4}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Write your structured technical explanation..."
              className="w-full p-2.5 text-xs border border-slate-200 rounded-lg"
            />
            <button onClick={submitAnswer} className="px-4 py-2 bg-slate-900 text-white rounded-lg text-xs font-medium hover:bg-slate-800">
              Evaluate Response
            </button>
          </div>
        )}

        {evalResult && (
          <div className="p-3 rounded-lg bg-blue-50 border border-blue-200 text-xs space-y-1.5">
            <div className="flex justify-between font-bold text-blue-900">
              <span>{evalResult.verdict}</span>
              <span>{evalResult.score}/100</span>
            </div>
            {evalResult.feedback.map((f, i) => (
              <p key={i} className="text-blue-800">• {f}</p>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
