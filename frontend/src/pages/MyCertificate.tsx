import { useQuery } from "@tanstack/react-query";
import { FileBadge2, Download } from "lucide-react";
import { api } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export default function MyCertificate() {
  const { data, isLoading } = useQuery({
    queryKey: ["my-cert"],
    queryFn: async () => (await api.get("/certificates/mine")).data.certificate,
  });

  if (isLoading) return <div className="text-slate-500">Loading…</div>;
  if (!data)
    return (
      <div className="card p-10 text-center">
        <div className="font-medium text-slate-700">No active certificate</div>
        <p className="text-sm text-slate-500 mt-1">Contact the CA administrator.</p>
      </div>
    );

  const downloadPem = () => {
    const blob = new Blob([data.certificate_pem], { type: "application/x-pem-file" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${data.user.username}.cert.pem`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">My certificate</h1>
          <p className="text-slate-500">Your X.509 v3 identity certificate signed by the ApproveTrust Root CA.</p>
        </div>
        <button className="btn-secondary" onClick={downloadPem}>
          <Download className="h-4 w-4" />
          Download PEM
        </button>
      </div>

      <div className="card p-6">
        <div className="flex items-start gap-3">
          <div className="h-11 w-11 rounded-xl bg-brand-100 text-brand-700 grid place-items-center">
            <FileBadge2 className="h-6 w-6" />
          </div>
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <div className="font-semibold text-slate-900">{data.subject.commonName}</div>
              <StatusBadge status={data.status} />
            </div>
            <div className="text-sm text-slate-500">{data.subject.emailAddress}</div>
          </div>
        </div>

        <div className="mt-5 grid sm:grid-cols-2 gap-3 text-sm">
          <KV label="Serial number" value={data.serial_number} mono />
          <KV label="Subject CN" value={data.subject.commonName} />
          <KV label="Subject OU" value={data.subject.organizationalUnitName} />
          <KV label="Subject O" value={data.subject.organizationName} />
          <KV label="Issuer CN" value={data.issuer.commonName} />
          <KV label="Issuer O" value={data.issuer.organizationName} />
          <KV label="Issued at" value={new Date(data.issued_at).toLocaleString()} />
          <KV label="Expires at" value={new Date(data.expires_at).toLocaleString()} />
          <KV
            label="Public key SHA-256"
            value={data.public_key_fingerprint}
            mono
            full
          />
        </div>
      </div>

      <div className="card p-5">
        <div className="text-sm font-medium text-slate-700 mb-2">PEM</div>
        <pre className="text-[11px] font-mono bg-slate-900 text-slate-100 p-4 rounded-xl overflow-auto leading-snug">
{data.certificate_pem}
        </pre>
      </div>
    </div>
  );
}

function KV({ label, value, mono, full }: { label: string; value?: string; mono?: boolean; full?: boolean }) {
  return (
    <div className={`rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 ${full ? "sm:col-span-2" : ""}`}>
      <div className="text-[11px] uppercase tracking-wide text-slate-500">{label}</div>
      <div className={`text-sm text-slate-900 ${mono ? "font-mono break-all" : ""}`}>{value || "—"}</div>
    </div>
  );
}
