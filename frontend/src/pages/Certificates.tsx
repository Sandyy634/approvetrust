import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Ban } from "lucide-react";
import { useState } from "react";
import { api, CertificateSummary } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { useToast } from "../components/Toast";

export default function Certificates() {
  const qc = useQueryClient();
  const { toast } = useToast();
  const { data } = useQuery({
    queryKey: ["admin", "certificates"],
    queryFn: async () =>
      (await api.get<{ certificates: CertificateSummary[] }>("/admin/certificates")).data.certificates,
  });

  const [confirmId, setConfirmId] = useState<number | null>(null);
  const [reason, setReason] = useState("");

  const revoke = async () => {
    if (!confirmId) return;
    try {
      await api.post(`/admin/certificates/${confirmId}/revoke`, { reason: reason || "unspecified" });
      toast("Certificate revoked", "success");
      setConfirmId(null);
      setReason("");
      qc.invalidateQueries({ queryKey: ["admin", "certificates"] });
      qc.invalidateQueries({ queryKey: ["admin", "stats"] });
    } catch (e: any) {
      toast(e?.response?.data?.error || "Revocation failed", "error");
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Certificates</h1>
        <p className="text-slate-500">All issued X.509 certificates and their status.</p>
      </div>

      <div className="card overflow-hidden">
        <table className="w-full">
          <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <Th>User</Th>
              <Th>Serial</Th>
              <Th>Status</Th>
              <Th>Issued</Th>
              <Th>Expires</Th>
              <Th>Revoked</Th>
              <Th>Actions</Th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data ?? []).map((c) => (
              <tr key={c.id} className="hover:bg-slate-50">
                <Td>
                  <div className="font-medium text-slate-900">{c.full_name}</div>
                  <div className="text-xs text-slate-500 capitalize">@{c.username} · {c.role}</div>
                </Td>
                <Td className="font-mono text-xs text-slate-700">{c.serial_number.slice(0, 16)}…</Td>
                <Td>
                  <StatusBadge status={c.status} />
                </Td>
                <Td className="text-sm text-slate-600">{new Date(c.issued_at).toLocaleDateString()}</Td>
                <Td className="text-sm text-slate-600">{new Date(c.expires_at).toLocaleDateString()}</Td>
                <Td className="text-sm text-slate-600">
                  {c.revoked_at ? (
                    <div>
                      <div>{new Date(c.revoked_at).toLocaleDateString()}</div>
                      <div className="text-xs text-slate-500">{c.revocation_reason}</div>
                    </div>
                  ) : (
                    "—"
                  )}
                </Td>
                <Td>
                  {c.status === "valid" ? (
                    <button onClick={() => setConfirmId(c.id)} className="btn-secondary text-rose-700">
                      <Ban className="h-3.5 w-3.5" />
                      Revoke
                    </button>
                  ) : (
                    <span className="text-xs text-slate-400">—</span>
                  )}
                </Td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {confirmId !== null && (
        <div className="fixed inset-0 bg-slate-900/30 backdrop-blur-sm grid place-items-center p-4 z-50">
          <div className="card p-6 max-w-md w-full">
            <div className="flex items-center gap-3 mb-3">
              <div className="h-10 w-10 rounded-xl bg-rose-100 text-rose-700 grid place-items-center">
                <Ban className="h-5 w-5" />
              </div>
              <div>
                <div className="font-semibold text-slate-900">Revoke certificate</div>
                <div className="text-sm text-slate-500">
                  The user will not be able to authenticate or sign further decisions.
                </div>
              </div>
            </div>
            <div>
              <label className="label">Reason</label>
              <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. key compromise" />
            </div>
            <div className="mt-4 flex justify-end gap-2">
              <button className="btn-ghost" onClick={() => setConfirmId(null)}>
                Cancel
              </button>
              <button className="btn-danger" onClick={revoke}>
                Revoke certificate
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function Th({ children }: { children: React.ReactNode }) {
  return <th className="text-left font-medium px-4 py-2.5">{children}</th>;
}
function Td({ children, className }: { children: React.ReactNode; className?: string }) {
  return <td className={`px-4 py-3 align-top ${className ?? ""}`}>{children}</td>;
}
