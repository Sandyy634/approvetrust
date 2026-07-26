import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ShieldCheck, KeyRound, FileBadge2 } from "lucide-react";
import { api } from "../api";

export default function Register() {
  const nav = useNavigate();
  const [form, setForm] = useState({
    username: "",
    full_name: "",
    email: "",
    role: "employee",
    password: "",
  });
  const [issued, setIssued] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const { data } = await api.post("/auth/register", form);
      setIssued(data);
    } catch (e: any) {
      setError(e?.response?.data?.message || e?.response?.data?.error || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  if (issued) {
    const cert = issued.certificate;
    return (
      <div className="min-h-screen grid place-items-center bg-slate-50 p-6">
        <div className="card max-w-2xl w-full p-8">
          <div className="flex items-center gap-3 mb-6">
            <div className="h-11 w-11 grid place-items-center rounded-xl bg-emerald-100 text-emerald-700">
              <FileBadge2 className="h-6 w-6" />
            </div>
            <div>
              <div className="text-xl font-semibold text-slate-900">Certificate issued</div>
              <div className="text-sm text-slate-500">
                The Root CA has signed your X.509 certificate. You can now sign in.
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm">
            <KV label="Username" value={issued.user.username} />
            <KV label="Role" value={issued.user.role} />
            <KV label="Serial number" mono value={cert.serial_number} />
            <KV label="Issued" value={new Date(cert.issued_at).toLocaleString()} />
            <KV label="Expires" value={new Date(cert.expires_at).toLocaleString()} />
            <KV label="Public key fingerprint" mono value={issued.public_key_fingerprint} />
          </div>

          <div className="mt-6 flex gap-3">
            <button onClick={() => nav("/login")} className="btn-primary">
              Continue to sign in
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen grid place-items-center bg-slate-50 p-6">
      <div className="w-full max-w-lg">
        <div className="text-center mb-6">
          <div className="inline-flex items-center gap-2 text-brand-700">
            <ShieldCheck className="h-5 w-5" />
            <span className="font-semibold">ApproveTrust</span>
          </div>
        </div>
        <div className="card p-7">
          <h2 className="text-2xl font-semibold text-slate-900 mb-1">Enroll for a certificate</h2>
          <p className="text-sm text-slate-500 mb-6">
            We generate an RSA-2048 key pair, encrypt your private key with a
            scrypt-derived key, and have the CA sign your CSR.
          </p>

          <form onSubmit={submit} className="space-y-4">
            <Field label="Full name">
              <input
                className="input"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                required
              />
            </Field>
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Username">
                <input
                  className="input"
                  value={form.username}
                  onChange={(e) => setForm({ ...form, username: e.target.value })}
                  required
                />
              </Field>
              <Field label="Email">
                <input
                  type="email"
                  className="input"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  required
                />
              </Field>
            </div>
            <Field label="Role">
              <select
                className="input"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                <option value="employee">Employee</option>
                <option value="manager">Manager</option>
                <option value="admin">Administrator</option>
                <option value="ca">Certificate Authority</option>
              </select>
            </Field>
            <Field label="Password">
              <input
                type="password"
                className="input"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                minLength={8}
                required
              />
              <p className="mt-1.5 text-xs text-slate-500">
                Used to encrypt your private key at rest (scrypt-derived KEK).
              </p>
            </Field>

            {error && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-sm text-rose-700">
                {error}
              </div>
            )}

            <button className="btn-primary w-full" disabled={loading}>
              <KeyRound className="h-4 w-4" />
              {loading ? "Generating key pair & signing CSR…" : "Enroll & request certificate"}
            </button>
          </form>

          <div className="mt-5 text-center text-sm text-slate-600">
            Already enrolled?{" "}
            <Link to="/login" className="text-brand-700 font-medium hover:underline">
              Sign in
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="label">{label}</label>
      {children}
    </div>
  );
}

function KV({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2">
      <div className="text-[11px] uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`text-sm text-slate-900 ${mono ? "font-mono break-all" : ""}`}>{value}</div>
    </div>
  );
}
