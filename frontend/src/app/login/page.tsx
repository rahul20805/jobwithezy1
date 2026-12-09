"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { KeyRound, ShieldCheck, UserPlus } from "lucide-react";
import { apiFetch, AuthUser, setAuthSession, SUPPORTED_ROLES } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register" | "reset">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("Student");
  const [consentTerms, setConsentTerms] = useState(true);
  const [consentAi, setConsentAi] = useState(false);
  const [verifyToken, setVerifyToken] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setAuthSession(res.access_token, res.user);
      router.push("/");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const res = await apiFetch<{
        access_token: string;
        user: AuthUser;
        verification_token_dev_only: string;
      }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          full_name: fullName,
          role,
          consent_service_terms: consentTerms,
          consent_ai_training: consentAi,
        }),
      });
      setAuthSession(res.access_token, res.user);
      setVerifyToken(res.verification_token_dev_only);
      setMessage(
        `Registered as ${res.user.role}. Dev email verification token: ${res.verification_token_dev_only}`
      );
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleVerifyEmail = async () => {
    setError("");
    try {
      await apiFetch("/api/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ token: verifyToken }),
      });
      setMessage("Email verified successfully!");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleResetRequest = async () => {
    setError("");
    try {
      const res = await apiFetch<{ message: string; reset_token_dev_only?: string }>(
        "/api/auth/password-reset/request",
        { method: "POST", body: JSON.stringify({ email }) }
      );
      if (res.reset_token_dev_only) setResetToken(res.reset_token_dev_only);
      setMessage(res.message);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleResetConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await apiFetch("/api/auth/password-reset/confirm", {
        method: "POST",
        body: JSON.stringify({ token: resetToken, new_password: newPassword }),
      });
      setMessage("Password reset complete. You can now sign in.");
      setMode("login");
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="max-w-lg mx-auto bg-white rounded-2xl border border-slate-200 p-6 space-y-5 shadow-sm">
      <div>
        <h1 className="text-xl font-bold">JOBWITH EZY1 Account Access</h1>
        <p className="text-xs text-slate-500">
          Role-based authentication across all 11 platform personas with data isolation & audit logging.
        </p>
      </div>

      <div className="flex gap-2 text-xs">
        <button
          onClick={() => setMode("login")}
          className={`flex-1 py-2 rounded-lg font-medium ${
            mode === "login" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"
          }`}
        >
          Sign In
        </button>
        <button
          onClick={() => setMode("register")}
          className={`flex-1 py-2 rounded-lg font-medium ${
            mode === "register" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"
          }`}
        >
          Create Account
        </button>
        <button
          onClick={() => setMode("reset")}
          className={`flex-1 py-2 rounded-lg font-medium ${
            mode === "reset" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"
          }`}
        >
          Reset Password
        </button>
      </div>

      {error && <div className="p-3 rounded-lg bg-rose-50 text-rose-700 text-xs">{error}</div>}
      {message && <div className="p-3 rounded-lg bg-emerald-50 text-emerald-700 text-xs break-all">{message}</div>}

      {mode === "login" && (
        <form onSubmit={handleLogin} className="space-y-3 text-xs">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <button
            type="submit"
            className="w-full py-2.5 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 inline-flex items-center justify-center gap-1.5"
          >
            <KeyRound className="w-4 h-4" /> Sign In
          </button>
        </form>
      )}

      {mode === "register" && (
        <form onSubmit={handleRegister} className="space-y-3 text-xs">
          <input
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Full name"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email address"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <input
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password (min 8 chars)"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <select
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full p-2.5 border border-slate-200 rounded-lg bg-white"
          >
            {SUPPORTED_ROLES.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-slate-600">
            <input type="checkbox" checked={consentTerms} onChange={(e) => setConsentTerms(e.target.checked)} required />
            I accept the JOBWITH EZY1 privacy & service terms.
          </label>
          <label className="flex items-center gap-2 text-slate-600">
            <input type="checkbox" checked={consentAi} onChange={(e) => setConsentAi(e.target.checked)} />
            Optional: allow anonymized interaction feedback for model evaluation.
          </label>
          <button
            type="submit"
            className="w-full py-2.5 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 inline-flex items-center justify-center gap-1.5"
          >
            <UserPlus className="w-4 h-4" /> Register Account
          </button>

          {verifyToken && (
            <div className="pt-2 border-t border-slate-200 space-y-2">
              <div className="font-medium text-slate-700">Verify Email (Dev Token)</div>
              <div className="flex gap-2">
                <input
                  value={verifyToken}
                  onChange={(e) => setVerifyToken(e.target.value)}
                  className="flex-1 p-2 border border-slate-200 rounded-lg"
                />
                <button
                  type="button"
                  onClick={handleVerifyEmail}
                  className="px-3 py-2 bg-emerald-600 text-white rounded-lg font-medium inline-flex items-center gap-1"
                >
                  <ShieldCheck className="w-3.5 h-3.5" /> Verify
                </button>
              </div>
            </div>
          )}
        </form>
      )}

      {mode === "reset" && (
        <form onSubmit={handleResetConfirm} className="space-y-3 text-xs">
          <div className="flex gap-2">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Account email"
              className="flex-1 p-2.5 border border-slate-200 rounded-lg"
            />
            <button
              type="button"
              onClick={handleResetRequest}
              className="px-3 py-2 bg-slate-900 text-white rounded-lg font-medium"
            >
              Get Token
            </button>
          </div>
          <input
            value={resetToken}
            onChange={(e) => setResetToken(e.target.value)}
            placeholder="Reset token"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <input
            type="password"
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="New password (min 8 chars)"
            className="w-full p-2.5 border border-slate-200 rounded-lg"
          />
          <button type="submit" className="w-full py-2.5 bg-blue-600 text-white rounded-lg font-medium">
            Confirm Password Reset
          </button>
        </form>
      )}
    </div>
  );
}
