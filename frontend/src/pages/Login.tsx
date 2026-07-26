import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldCheck, KeyRound, FileSignature, ScanSearch, CheckCircle2, AlertCircle } from "lucide-react";
import clsx from "clsx";
import { useAuth } from "../auth";

type Step = "idle" | "challenge" | "signing" | "verifying" | "done" | "error";

const STEPS: { key: Step; label: string; icon: React.ReactNode }[] = [
  { key: "challenge", label: "Requesting cryptographic challenge", icon: <ScanSearch className="h-4 w-4" /> },
  { key: "signing", label: "Signing nonce with your private key", icon: <FileSignature className="h-4 w-4" /> },
  { key: "verifying", label: "Verifying signature against your X.509 certificate", icon: <KeyRound className="h-4 w-4" /> },
];

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [step, setStep] = useState<Step>("idle");
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStep("challenge");
    try {
      // Visual pacing for the auth ceremony — purely cosmetic.
      await new Promise((r) => setTimeout(r, 250));
      setStep("signing");
      await new Promise((r) => setTimeout(r, 250));
      setStep("verifying");
      await login(username.trim().toLowerCase(), password);
      setStep("done");
      setTimeout(() => nav("/"), 400);
    } catch (e: any) {
      setStep("error");
      const code = e?.response?.data?.error;
      const map: Record<string, string> = {
        invalid_credentials: "Username or password is incorrect.",
        certificate_invalid: "Your certificate has been revoked or expired. Contact the CA.",
        nonce_expired: "Challenge expired. Please try again.",
        nonce_replayed: "Challenge already consumed. Please try again.",
        signature_invalid: "Signature verification failed.",
      };
      setError(map[code] || e?.response?.data?.message || "Authentication failed.");
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      <div className="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-brand-700 via-brand-800 to-slate-900 text-white">
        <div className="flex items-center gap-3">
          <div className="h-10 w-10 grid place-items-center rounded-xl bg-white/10 backdrop-blur">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <div>
            <div className="font-semibold">ApproveTrust</div>
            <div className="text-xs text-brand-200">PKI Approval System</div>
          </div>
        </div>

        <div className="space-y-6">
          <h1 className="text-3xl font-semibold leading-tight">
            Every approval is digitally signed.
          </h1>
          <p className="text-brand-100/90 leading-relaxed">
            ApproveTrust pairs each user with an RSA-2048 key pair and a CA-issued X.509
            certificate. Logins use challenge–response. Approvals carry a verifiable
            digital signature that detects any tampering and survives revocation checks.
          </p>
          <div className="grid grid-cols-2 gap-3">
            <Pillar title="Authentication" body="Challenge–response with a CA-signed certificate." />
            <Pillar title="Non-repudiation" body="RSA-PSS signatures over canonical payloads." />
            <Pillar title="Integrity" body="SHA-256 digest binds every signed decision." />
            <Pillar title="Revocation" body="Compromised keys are revoked via a live CRL." />
          </div>
        </div>

        <div className="text-xs text-brand-200/80">
          © ApproveTrust · Practical Cryptography coursework
        </div>
      </div>

      <div className="flex items-center justify-center p-6 lg:p-12">
        <div className="w-full max-w-md">
          <div className="card p-7">
            <div className="mb-6">
              <h2 className="text-2xl font-semibold text-slate-900">Sign in</h2>
              <p className="text-sm text-slate-500 mt-1">
                We will request a one-time challenge and verify your signature.
              </p>
            </div>

            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="label">Username</label>
                <input
                  className="input"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  required
                />
              </div>
              <div>
                <label className="label">Password</label>
                <input
                  type="password"
                  className="input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
                <p className="mt-1.5 text-xs text-slate-500">
                  Unlocks your encrypted private key locally on the server (scrypt KDF).
                </p>
              </div>
              <button
                type="submit"
                className="btn-primary w-full"
                disabled={step !== "idle" && step !== "error" && step !== "done"}
              >
                <ShieldCheck className="h-4 w-4" />
                Authenticate
              </button>
            </form>

            {step !== "idle" && (
              <div className="mt-6 border-t border-slate-100 pt-5 space-y-2.5">
                {STEPS.map((s, i) => {
                  const order = STEPS.findIndex((x) => x.key === step);
                  const done = order > i || step === "done";
                  const active = order === i && step !== "done" && step !== "error";
                  const failed = step === "error" && order === i;
                  return (
                    <div
                      key={s.key}
                      className={clsx(
                        "flex items-center gap-3 text-sm",
                        done && "text-emerald-700",
                        active && "text-brand-700",
                        failed && "text-rose-700",
                        !done && !active && !failed && "text-slate-400"
                      )}
                    >
                      <span
                        className={clsx(
                          "h-6 w-6 grid place-items-center rounded-full",
                          done && "bg-emerald-100",
                          active && "bg-brand-100 animate-pulse",
                          failed && "bg-rose-100",
                          !done && !active && !failed && "bg-slate-100"
                        )}
                      >
                        {done ? (
                          <CheckCircle2 className="h-3.5 w-3.5" />
                        ) : failed ? (
                          <AlertCircle className="h-3.5 w-3.5" />
                        ) : (
                          s.icon
                        )}
                      </span>
                      {s.label}
                    </div>
                  );
                })}
                {error && (
                  <div className="mt-2 rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">
                    {error}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="mt-5 text-center text-sm text-slate-600">
            New here?{" "}
            <Link to="/register" className="text-brand-700 font-medium hover:underline">
              Enroll for a certificate
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function Pillar({ title, body }: { title: string; body: string }) {
  return (
    <div className="rounded-xl border border-white/15 bg-white/5 backdrop-blur p-4">
      <div className="text-sm font-semibold">{title}</div>
      <div className="text-xs text-brand-100/80 mt-1">{body}</div>
    </div>
  );
}
