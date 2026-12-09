const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000";

export const SUPPORTED_ROLES = [
  "Student",
  "Fresher",
  "Experienced professional",
  "Researcher",
  "Freelancer",
  "Career switcher",
  "Recruiter",
  "Employer",
  "Startup founder",
  "University representative",
  "Administrator",
];

export interface AuthUser {
  id: number;
  email: string;
  full_name: string;
  role: string;
  email_verified: boolean;
}

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("jobwithezy1_token");
}

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("jobwithezy1_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUser;
  } catch {
    return null;
  }
}

export function setAuthSession(token: string, user: AuthUser): void {
  if (typeof window === "undefined") return;
  localStorage.setItem("jobwithezy1_token", token);
  localStorage.setItem("jobwithezy1_user", JSON.stringify(user));
  window.dispatchEvent(new Event("auth-changed"));
}

export function clearAuthSession(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem("jobwithezy1_token");
  localStorage.removeItem("jobwithezy1_user");
  window.dispatchEvent(new Event("auth-changed"));
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAuthToken();
  const isFormData = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`API ${res.status}: ${txt}`);
  }
  return res.json() as Promise<T>;
}

export interface OverviewResponse {
  brand: string;
  counts: {
    master_company_leads: number;
    unique_company_leads: number;
    company_aliases: number;
    company_sources: number;
    total_opportunity_records: number;
    verified_open_opportunities: number;
    lead_or_signal_records: number;
    contacts: number;
    outreach_leads: number;
    country_portals: number;
    verification_logs: number;
    applications_tracked: number;
  };
  transparency_note: string;
  top_countries: { country: string; count: number }[];
  top_industries: { industry: string; count: number }[];
  verification_tiers: { tier: string; count: number }[];
  coverage: {
    batch_name: string;
    region_or_measure: string;
    metric_a: string;
    metric_b: string;
    metric_c: string;
    metric_d: string;
    notes: string;
  }[];
}

export interface ScoreBreakdown {
  K_technical_skills: number;
  R_career_relevance: number;
  E_education_experience: number;
  L_location_preference: number;
  P_compensation_preference: number;
  F_listing_freshness: number;
  V_verification_confidence: number;
  total_score: number;
}

export interface OpportunityMatch {
  id: number;
  company_name: string;
  country: string;
  city: string;
  title: string;
  domain: string;
  opportunity_type: string;
  source_sheet: string;
  direct_apply_url: string;
  official_description_url: string;
  deadline: string;
  duration: string;
  pay_stipend: string;
  required_skills: string;
  preferred_skills: string;
  education_requirement: string;
  work_mode: string;
  international_eligibility: string;
  visa_relocation: string;
  apply_from_india: string;
  before_graduation: string;
  checked_date: string;
  why_apply_caveat: string;
  evidence_status: string;
  is_verified_open: boolean;
  eligibility_status: "eligible" | "unclear" | "ineligible";
  eligibility_reasons: string[];
  match_score: number;
  score_breakdown: ScoreBreakdown;
  missing_skills: string[];
}

export interface CandidateProfile {
  id: number;
  user_id?: number | null;
  full_name: string;
  career_level: string;
  preferred_domain: string;
  preferred_occupations?: string;
  preferred_industries?: string;
  country_of_residence: string;
  work_authorization?: string;
  relocation_preference?: string;
  visa_sponsorship_required?: boolean;
  skills_csv: string;
  work_preference: string;
  career_objective: string;
  graduation_year: number;
  availability?: string;
  daily_learning_hours: number;
  expected_stipend_monthly_usd: number;
  languages_csv: string;
  github_url: string;
  linkedin_url: string;
  portfolio_url?: string;
  resume_text: string;
}
