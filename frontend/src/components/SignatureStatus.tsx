import { ShieldCheck, ShieldAlert, ShieldQuestion, RefreshCw } from "lucide-react";
import clsx from "clsx";
import { useState } from "react";
import { api, VerifyResult } from "../api";

interface Props {
  requestId: number;
  initial?: VerifyResult;
  compact?: boolean;
}

export function SignatureStatus({ requestId, initial, compact }: Props) {
  const [result, setResult] = useState<VerifyResult | null>(initial ?? null);
  const [loading, setLoading] = useState(false);

  const verify = async () => {
    setLoading(true);
    try {
      const { data } = await api.get(`/requests/${requestId}/verify`);
      setResult(data);
    } finally {
      setLoading(false);
    }
  };

  if (!result) {
    return (
      <button onClick={verify} disabled={loading} className="btn-secondary">
        <ShieldQuestion className="h-4 w-4" />
        {loading ? "Verifying…" : "Verify signature"}
      </button>
    );
  }

  const ok = result.verified;
  const mathOk = result.signature_math_ok ?? false;
  const trustOk = result.certificate_trusted_now ?? false;

  if (compact) {
    return (
      <span
        className={clsx(
          "badge ring-1 ring-inset",
          ok
            ? "bg-emerald-50 text-emerald-700 ring-emerald-200"
            : "bg-rose-50 text-rose-700 ring-rose-200"
        )}
      >
        {ok ? (
          <ShieldCheck className="h-3.5 w-3.5" />
        ) : (
          <ShieldAlert className="h-3.5 w-3.5" />
        )}
        {ok ? "Signature valid" : "Signature invalid"}
      </span>
    );
  }

  return (
    <div className={clsx("card p-5", ok ? "border-emerald-200" : "border-rose-200")}>
      <div className="flex items-start gap-3">
        <div
          className={clsx(
            "h-11 w-11 rounded-xl grid place-items-center",
            ok ? "bg-emerald-100 text-emerald-700" : "bg-rose-100 text-rose-700"
          )}
        >
          {ok ? <ShieldCheck className="h-6 w-6" /> : <ShieldAlert className="h-6 w-6" />}
        </div>
        <div className="flex-1">
          <div className="text-base font-semibold text-slate-900">
            {ok ? "Signature verified" : "Signature failed verification"}
          </div>
          <div className="text-sm text-slate-500">
            {ok
              ? "The digital signature matches the canonical payload and the signer's certificate is currently trusted."
              : !mathOk
              ? "The signature does not match the stored payload — the data appears tampered."
              : "The signature math is valid, but the signer's certificate is no longer trusted (revoked or expired)."}
          </div>
        </div>
        <button onClick={verify} disabled={loading} className="btn-ghost">
          <RefreshCw className={clsx("h-4 w-4", loading && "animate-spin")} />
          Re-verify
        </button>
      </div>

      <div className="mt-4 grid sm:grid-cols-2 gap-3 text-sm">
        <KV label="Signature math" value={mathOk ? "OK" : "FAIL"} ok={mathOk} />
        <KV label="Certificate trusted" value={trustOk ? "Yes" : "No"} ok={trustOk} />
        {result.signer && <KV label="Signer" value={`${result.signer.full_name} (@${result.signer.username})`} />}
        {result.certificate?.serial_number && (
          <KV label="Cert serial" value={result.certificate.serial_number.slice(0, 16) + "…"} mono />
        )}
        {result.signed_at && <KV label="Signed at" value={new Date(result.signed_at).toLocaleString()} />}
        {result.payload_sha256 && (
          <KV label="Payload SHA-256" value={result.payload_sha256.slice(0, 24) + "…"} mono />
        )}
      </div>
    </div>
  );
}

function KV({ label, value, ok, mono }: { label: string; value: string; ok?: boolean; mono?: boolean }) {
  return (
    <div>
      <div className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</div>
      <div
        className={clsx(
          "mt-0.5 text-sm",
          mono && "font-mono text-xs",
          ok === true && "text-emerald-700",
          ok === false && "text-rose-700"
        )}
      >
        {value}
      </div>
    </div>
  );
}
