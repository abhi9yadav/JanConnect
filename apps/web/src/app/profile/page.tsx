"use client";

import Link from "next/link";
import { useState } from "react";
import { useAppContext } from "@/components/Providers";
import { API_BASE } from "@/lib/api";

export default function ProfilePage() {
  const { authToken, userEmail, setAuth, logout, followedAreas } = useAppContext();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [msg, setMsg] = useState("");

  async function submitAuth(e: React.FormEvent) {
    e.preventDefault();
    setMsg("");
    const endpoint = mode === "login" ? "/auth/login" : "/auth/register";
    const payload =
      mode === "login"
        ? { email, password }
        : { email, password, display_name: displayName, preferred_language: "hi" };

    const r = await fetch(`${API_BASE}${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!r.ok) {
      setMsg(await r.text());
      return;
    }
    const data = (await r.json()) as { access_token: string; email: string };
    setAuth(data.access_token, data.email);
  }

  async function deleteAccount() {
    if (!authToken) return;
    const r = await fetch(`${API_BASE}/auth/me`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${authToken}` },
    });
    if (r.ok) {
      logout();
      setMsg("Account anonymized and deleted.");
    }
  }

  return (
    <div className="max-w-lg space-y-5">
      <h1 className="text-xl font-bold text-[#0f2942]">Citizen Profile & Account</h1>

      {msg && (
        <div className="rounded border border-slate-200 bg-slate-100 p-3 text-xs">{msg}</div>
      )}

      {authToken ? (
        <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
          <div className="text-sm">
            Signed in as <strong>{userEmail}</strong>
          </div>
          <div className="text-xs text-slate-600">
            Followed areas on this device: {followedAreas.length}{" "}
            <Link href="/onboarding" className="text-emerald-700 underline">
              Manage
            </Link>{" "}
            |{" "}
            <Link href="/bookmarks" className="text-emerald-700 underline">
              Bookmarks
            </Link>
          </div>
          <div className="flex gap-3 pt-2">
            <button
              onClick={logout}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Sign Out
            </button>
            <button
              onClick={deleteAccount}
              className="rounded-lg bg-red-700 px-4 py-2 text-xs font-semibold text-white"
            >
              Delete Account
            </button>
          </div>
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex gap-2">
            <button
              onClick={() => setMode("login")}
              className={`rounded px-3 py-1.5 text-xs font-semibold ${
                mode === "login" ? "bg-[#0f2942] text-white" : "bg-slate-100"
              }`}
            >
              Sign In
            </button>
            <button
              onClick={() => setMode("register")}
              className={`rounded px-3 py-1.5 text-xs font-semibold ${
                mode === "register" ? "bg-[#0f2942] text-white" : "bg-slate-100"
              }`}
            >
              Register
            </button>
          </div>

          <form onSubmit={submitAuth} className="space-y-3">
            {mode === "register" && (
              <input
                required
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Display Name"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            )}
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Email"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password (min 8 characters)"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-lg bg-emerald-700 py-2.5 text-sm font-semibold text-white"
            >
              {mode === "login" ? "Sign In" : "Create Citizen Account"}
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
