import { useCallback, useEffect, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

type Summary = {
  referral_code: string;
  referral_link_path: string;
  total_referrals: number;
  qualified_referrals: number;
  available_days: number;
  claimed_days: number;
  claim_limit_days: number;
  remaining_claim_days: number;
  subscription_expires_at: number | null;
};

function csrfToken(): string {
  const item = document.cookie.split("; ").find((part) => part.startsWith("flexy_csrf="));
  return item ? decodeURIComponent(item.slice("flexy_csrf=".length)) : "";
}

export function ReferralRewards() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const response = await fetch(API_BASE + "/api/referrals/me", { credentials: "include" });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail ?? "Could not load referral rewards.");
      setSummary(payload as Summary);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load referral rewards.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const referralLink = summary
    ? window.location.origin + summary.referral_link_path
    : "";

  const copyLink = async () => {
    if (!referralLink) return;
    try {
      await navigator.clipboard.writeText(referralLink);
      setNotice("Referral link copied. Share it with a friend!");
    } catch {
      setError("Clipboard access is unavailable. Copy this link manually: " + referralLink);
    }
  };

  const claim = async () => {
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(API_BASE + "/api/referrals/claim", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrfToken() },
      });
      const payload = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(payload.detail ?? "Could not claim referral days.");
      setNotice(payload.message ?? "Referral days added.");
      await load();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not claim referral days.");
    } finally {
      setBusy(false);
    }
  };

  return <section className="panel referral-panel" aria-labelledby="referral-title">
    <p className="eyebrow">INVITE FRIENDS</p>
    <h2 id="referral-title">Refer &amp; Earn</h2>
    <p className="hint">Earn 2 subscription days when a friend joins through your link and verifies their email. You can claim up to 30 referral days in total.</p>
    {summary ? <>
      <div className="referral-stats">
        <div><strong>{summary.qualified_referrals}</strong><span>Successful referrals</span></div>
        <div><strong>{summary.available_days}</strong><span>Days available</span></div>
        <div><strong>{summary.claimed_days}/{summary.claim_limit_days}</strong><span>Days claimed</span></div>
      </div>
      <label>Your referral link<input readOnly value={referralLink} onFocus={(event) => event.currentTarget.select()} /></label>
      <div className="referral-actions">
        <button className="secondary" type="button" onClick={() => void copyLink()}>Copy invite link</button>
        <button className="primary" type="button" onClick={() => void claim()} disabled={busy || summary.available_days <= 0 || summary.remaining_claim_days <= 0}>
          {busy ? "Claiming…" : "Claim subscription days"}
        </button>
      </div>
      <p className="hint">Claim limit remaining: {summary.remaining_claim_days} days. Rewards above the limit cannot be claimed.</p>
    </> : <p className="hint">Loading your invite code…</p>}
    {notice && <p className="auth-notice" role="status">{notice}</p>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>;
}
