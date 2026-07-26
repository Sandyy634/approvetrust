import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { useState } from "react";
import { ArrowLeft, FileSignature, MessageSquare, FlaskConical } from "lucide-react";
import { api, ApprovalRequestItem, VerifyResult } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { SignatureStatus } from "../components/SignatureStatus";
import { useAuth } from "../auth";
import { useToast } from "../components/Toast";

export default function RequestDetail() {
  const { id } = useParams<{ id: string }>();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { user } = useAuth();
  const { toast } = useToast();

  const { data } = useQuery({
    queryKey: ["request", id],
    queryFn: async () => (await api.get<{ request: ApprovalRequestItem }>(`/requests/${id}`)).data.request,
  });
  const verify = useQuery({
    queryKey: ["request", id, "verify"],
    queryFn: async () => (await api.get<VerifyResult>(`/requests/${id}/verify`)).data,
    enabled: !!data?.signature,
  });

  const [decision, setDecision] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [password, setPassword] = useState("");
  const [signing, setSigning] = useState(false);

  const [tamper, setTamper] = useState<any>(null);
  const [tampering, setTampering] = useState(false);

  if (!data) return <div className="text-slate-500">Loading…</div>;

  const isManager = user!.role === "manager" || user!.role === "admin" || user!.role === "ca";
  const isAdmin = user!.role === "admin" || user!.role === "ca";

  const submitDecision = async () => {
    if (!decision || !password) return;
    setSigning(true);
    try {
      await api.post(`/requests/${id}/decision`, { decision, comment, password });
      toast(`Decision signed: ${decision}`, "success");
      setDecision(null);
      setComment("");
      setPassword("");
      qc.invalidateQueries({ queryKey: ["request", id] });
    } catch (e: any) {
      toast(e?.response?.data?.error || "Failed to sign decision", "error");
    } finally {
      setSigning(false);
    }
  };

  const runTamper = async () => {
    setTampering(true);
    try {
      const { data: t } = await api.post(`/admin/tamper-demo/${id}`);
      setTamper(t);
    } catch (e: any) {
      toast(e?.response?.data?.error || "Tamper demo failed", "error");
    } finally {
      setTampering(false);
    }
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <button onClick={() => nav(-1)} className="btn-ghost px-2">
        <ArrowLeft className="h-4 w-4" />
        Back
      </button>

      <div className="card p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-xs text-slate-500 uppercase tracking-wide">
              {data.type} · #{data.id}
            </div>
            <h1 className="text-2xl font-semibold text-slate-900 mt-1">{data.title}</h1>
            <div className="text-sm text-slate-500 mt-1">
              Submitted by {data.requester.full_name} (@{data.requester.username}) ·{" "}
              {new Date(data.created_at).toLocaleString()}
            </div>
          </div>
          <StatusBadge status={data.status} />
        </div>

        {data.amount !== null && (
          <div className="mt-4 rounded-xl bg-slate-50 border border-slate-200 px-4 py-3 inline-block">
            <div className="text-xs uppercase tracking-wide text-slate-500">Amount</div>
            <div className="text-lg font-semibold text-slate-900">
              {data.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })}
            </div>
          </div>
        )}

        {Object.keys(data.details).length > 0 && (
          <div className="mt-5">
            <div className="text-xs uppercase tracking-wide text-slate-500 mb-2">Details</div>
            <div className="grid sm:grid-cols-2 gap-2">
              {Object.entries(data.details).map(([k, v]) => (
                <div key={k} className="rounded-lg border border-slate-200 px-3 py-2 bg-white">
                  <div className="text-xs text-slate-500 capitalize">{k.replace(/_/g, " ")}</div>
                  <div className="text-sm text-slate-900">{String(v ?? "—")}</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {data.signature && (
        <div className="space-y-3">
          <SignatureStatus requestId={data.id} initial={verify.data ?? undefined} />
          {isAdmin && (
            <div className="card p-5">
              <div className="flex items-start gap-3">
                <div className="h-10 w-10 rounded-xl bg-amber-100 text-amber-700 grid place-items-center">
                  <FlaskConical className="h-5 w-5" />
                </div>
                <div className="flex-1">
                  <div className="font-semibold text-slate-900">Integrity tamper test</div>
                  <p className="text-sm text-slate-500">
                    Simulate a hostile edit to the stored request title and re-verify
                    the signature. The signature must fail — that's how we prove
                    integrity and non-repudiation.
                  </p>
                </div>
                <button onClick={runTamper} disabled={tampering} className="btn-secondary">
                  {tampering ? "Running…" : "Run tamper test"}
                </button>
              </div>
              {tamper && (
                <div className="mt-4 grid md:grid-cols-2 gap-3 text-sm">
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3">
                    <div className="font-medium text-emerald-800">Original payload</div>
                    <div className="text-xs text-emerald-700 mt-1">SHA-256:</div>
                    <div className="font-mono text-[11px] text-emerald-900 break-all">{tamper.original_sha256}</div>
                    <div className="mt-2 text-xs text-emerald-700">Verifies: ✓ {String(tamper.original_verifies)}</div>
                  </div>
                  <div className="rounded-lg border border-rose-200 bg-rose-50 p-3">
                    <div className="font-medium text-rose-800">Tampered payload</div>
                    <div className="text-xs text-rose-700 mt-1">SHA-256:</div>
                    <div className="font-mono text-[11px] text-rose-900 break-all">{tamper.tampered_sha256}</div>
                    <div className="mt-2 text-xs text-rose-700">Verifies: ✗ {String(tamper.tampered_verifies)}</div>
                  </div>
                  <div className="md:col-span-2 text-xs text-slate-600 italic">{tamper.explanation}</div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {isManager && data.status === "pending" && (
        <div className="card p-6">
          <div className="flex items-center gap-2 mb-3">
            <FileSignature className="h-5 w-5 text-brand-700" />
            <h2 className="text-base font-semibold text-slate-900">Sign your decision</h2>
          </div>
          <p className="text-sm text-slate-500 mb-4">
            You are <strong>digitally signing</strong> this decision. The canonical
            JSON below is hashed with SHA-256 and signed with your RSA private key
            (PSS padding). Verifiers will reject any tampered version forever.
          </p>

          <div className="flex flex-wrap gap-2 mb-4">
            {(["approved", "rejected", "changes_requested"] as const).map((d) => (
              <button
                key={d}
                onClick={() => setDecision(d)}
                className={`px-4 py-2 rounded-xl text-sm font-medium capitalize border transition ${
                  decision === d
                    ? d === "approved"
                      ? "border-emerald-500 bg-emerald-50 text-emerald-700"
                      : d === "rejected"
                      ? "border-rose-500 bg-rose-50 text-rose-700"
                      : "border-sky-500 bg-sky-50 text-sky-700"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {d.replace(/_/g, " ")}
              </button>
            ))}
          </div>

          {decision && (
            <div className="space-y-3">
              <div>
                <label className="label flex items-center gap-1.5">
                  <MessageSquare className="h-3.5 w-3.5" />
                  Comment (optional, included in signed payload)
                </label>
                <textarea
                  className="input min-h-[80px]"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                />
              </div>
              <div>
                <label className="label">Your password (unlocks your private key)</label>
                <input
                  type="password"
                  className="input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <div className="flex items-center justify-end gap-2">
                <button className="btn-ghost" onClick={() => setDecision(null)}>
                  Cancel
                </button>
                <button className="btn-primary" disabled={signing || !password} onClick={submitDecision}>
                  <FileSignature className="h-4 w-4" />
                  {signing ? "Signing…" : `Sign as “${decision.replace(/_/g, " ")}”`}
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
