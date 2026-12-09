"use client";

import { useEffect, useState } from "react";
import { ExternalLink, Globe, Mail, Rocket, Users } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface StartupLead {
  id: number;
  company_name: string;
  source_sheet: string;
  country: string;
  city: string;
  team_size: string;
  yc_cohort: string;
  technical_focus: string;
  website: string;
  evidence_url: string;
  india_remote_eligibility: string;
  named_contacts: string;
  public_contact: string;
  contact_caveat: string;
  suggested_mini_project: string;
  outreach_draft: string;
  verification_level: string;
}

interface ContactItem {
  id: number;
  company_name: string;
  contact_name: string;
  designation: string;
  contact_category: string;
  public_email: string;
  recruitment_email: string;
  official_contact_page: string;
  approach_notes: string;
}

interface PortalItem {
  id: number;
  country: string;
  resource_name: string;
  portal_type: string;
  url: string;
  language: string;
  use_case: string;
}

export default function StartupsPage() {
  const [tab, setTab] = useState<"startups" | "contacts" | "portals">("startups");
  const [leads, setLeads] = useState<StartupLead[]>([]);
  const [contacts, setContacts] = useState<ContactItem[]>([]);
  const [portals, setPortals] = useState<PortalItem[]>([]);
  const [selectedLead, setSelectedLead] = useState<StartupLead | null>(null);
  const [generated, setGenerated] = useState<{
    subject: string;
    draft: string;
    contact_caveat: string;
  } | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<{ items: StartupLead[] }>("/api/startups?limit=120"),
      apiFetch<{ items: ContactItem[] }>("/api/contacts"),
      apiFetch<{ items: PortalItem[] }>("/api/portals"),
    ]).then(([s, c, p]) => {
      setLeads(s.items);
      setContacts(c.items);
      setPortals(p.items);
      if (s.items.length > 0) setSelectedLead(s.items[0]);
    });
  }, []);

  const generateDraft = async (lead: StartupLead) => {
    setSelectedLead(lead);
    const res = await apiFetch<{ subject: string; draft: string; contact_caveat: string }>(
      "/api/startups/outreach",
      {
        method: "POST",
        body: JSON.stringify({ lead_id: lead.id }),
      }
    );
    setGenerated(res);
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold">Startup Intelligence, Contacts & Global Portals</h1>
        <p className="text-xs text-slate-500">
          Batch 4 YC Startup Outreach (100 prospects), HR & Founder directory, and 53 Country-Wise Job Portals.
        </p>
      </div>

      <div className="flex gap-2">
        <button
          onClick={() => setTab("startups")}
          className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
            tab === "startups" ? "bg-blue-600 text-white" : "bg-white border border-slate-200 text-slate-700"
          }`}
        >
          <Rocket className="w-3.5 h-3.5" /> Startup Outreach ({leads.length})
        </button>
        <button
          onClick={() => setTab("contacts")}
          className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
            tab === "contacts" ? "bg-blue-600 text-white" : "bg-white border border-slate-200 text-slate-700"
          }`}
        >
          <Users className="w-3.5 h-3.5" /> HR & Founder Contacts ({contacts.length})
        </button>
        <button
          onClick={() => setTab("portals")}
          className={`px-4 py-2 rounded-lg text-xs font-medium inline-flex items-center gap-1.5 ${
            tab === "portals" ? "bg-blue-600 text-white" : "bg-white border border-slate-200 text-slate-700"
          }`}
        >
          <Globe className="w-3.5 h-3.5" /> Country-Wise Portals ({portals.length})
        </button>
      </div>

      {tab === "startups" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <div className="lg:col-span-2 space-y-3 max-h-[700px] overflow-y-auto pr-1">
            {leads.map((l) => (
              <div
                key={l.id}
                className={`p-4 rounded-xl border bg-white transition ${
                  selectedLead?.id === l.id ? "border-blue-500 ring-1 ring-blue-200" : "border-slate-200"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm">{l.company_name}</span>
                      {l.yc_cohort && (
                        <span className="px-2 py-0.5 rounded bg-orange-50 text-orange-700 text-[11px] font-medium">
                          YC {l.yc_cohort}
                        </span>
                      )}
                      {l.team_size && (
                        <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px]">
                          Team: {l.team_size}
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-600 mt-1">
                      {l.country} · Focus: {l.technical_focus || l.source_sheet}
                    </div>
                    {l.named_contacts && (
                      <div className="text-xs text-slate-500 mt-1">Contact: {l.named_contacts}</div>
                    )}
                  </div>
                  <button
                    onClick={() => generateDraft(l)}
                    className="px-3 py-1.5 rounded-lg bg-blue-50 text-blue-700 hover:bg-blue-100 text-xs font-medium inline-flex items-center gap-1 shrink-0"
                  >
                    <Mail className="w-3.5 h-3.5" /> Draft Outreach
                  </button>
                </div>

                {l.suggested_mini_project && (
                  <div className="mt-2 text-xs bg-slate-50 p-2 rounded border border-slate-100 text-slate-700">
                    <strong>Suggested mini-project:</strong> {l.suggested_mini_project}
                  </div>
                )}

                <div className="mt-2 flex gap-3 text-xs">
                  {l.website?.startsWith("http") && (
                    <a href={l.website} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline inline-flex items-center gap-0.5">
                      Website <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                  {l.evidence_url?.startsWith("http") && (
                    <a href={l.evidence_url} target="_blank" rel="noreferrer" className="text-slate-600 hover:underline inline-flex items-center gap-0.5">
                      Founder/YC Evidence <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="bg-white p-5 rounded-xl border border-slate-200 h-fit space-y-3">
            <h2 className="font-semibold text-sm">Outreach Generator (Human Approval Gate)</h2>
            {selectedLead ? (
              <>
                <div className="text-xs text-slate-600">
                  Target: <strong>{selectedLead.company_name}</strong> ({selectedLead.named_contacts || "Team"})
                </div>
                <div className="p-2.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-800">
                  <strong>Contact caveat:</strong>{" "}
                  {generated?.contact_caveat || selectedLead.contact_caveat || "Verify public profile before outreach."}
                </div>
                <div>
                  <div className="text-[11px] font-medium text-slate-500 mb-1">Subject</div>
                  <div className="text-xs p-2 rounded bg-slate-50 border border-slate-200">
                    {generated?.subject || `Remote internship & scoped project idea — ${selectedLead.company_name}`}
                  </div>
                </div>
                <div>
                  <div className="text-[11px] font-medium text-slate-500 mb-1">Personalized Draft</div>
                  <textarea
                    readOnly
                    rows={9}
                    value={generated?.draft || selectedLead.outreach_draft || "Click Draft Outreach on a startup card."}
                    className="w-full text-xs p-2.5 rounded-lg border border-slate-200 bg-slate-50"
                  />
                </div>
                <p className="text-[11px] text-slate-400">
                  Human approval checkpoint: TalentOrbit AI never auto-sends cold emails without your review.
                </p>
              </>
            ) : (
              <div className="text-xs text-slate-500">Select a startup to customize outreach.</div>
            )}
          </div>
        </div>
      )}

      {tab === "contacts" && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {contacts.map((c) => (
            <div key={c.id} className="bg-white p-4 rounded-xl border border-slate-200 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-sm">{c.company_name}</span>
                <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">{c.contact_category}</span>
              </div>
              <div className="text-slate-700">
                {c.contact_name} — {c.designation}
              </div>
              <div className="text-slate-500">
                Email: {c.recruitment_email !== "Unverified" ? c.recruitment_email : c.public_email}
              </div>
              {c.approach_notes && <div className="text-slate-600 bg-slate-50 p-2 rounded">{c.approach_notes}</div>}
            </div>
          ))}
        </div>
      )}

      {tab === "portals" && (
        <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600">
              <tr>
                <th className="py-2.5 px-4">Country</th>
                <th className="py-2.5 px-4">Resource</th>
                <th className="py-2.5 px-4">Type</th>
                <th className="py-2.5 px-4">Language</th>
                <th className="py-2.5 px-4">Use Case</th>
                <th className="py-2.5 px-4">URL</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {portals.map((p) => (
                <tr key={p.id}>
                  <td className="py-2.5 px-4 font-medium">{p.country}</td>
                  <td className="py-2.5 px-4">{p.resource_name}</td>
                  <td className="py-2.5 px-4 text-slate-600">{p.portal_type}</td>
                  <td className="py-2.5 px-4 text-slate-600">{p.language}</td>
                  <td className="py-2.5 px-4 text-slate-600">{p.use_case}</td>
                  <td className="py-2.5 px-4">
                    {p.url.startsWith("http") && (
                      <a href={p.url} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline inline-flex items-center gap-0.5">
                        Open <ExternalLink className="w-3 h-3" />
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
  );
}
