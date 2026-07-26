import clsx from "clsx";

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    pending: "bg-amber-50 text-amber-700 ring-amber-200",
    approved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    rejected: "bg-rose-50 text-rose-700 ring-rose-200",
    changes_requested: "bg-sky-50 text-sky-700 ring-sky-200",
    valid: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    revoked: "bg-rose-50 text-rose-700 ring-rose-200",
    expired: "bg-slate-100 text-slate-600 ring-slate-200",
  };
  const cls = map[status] || "bg-slate-100 text-slate-600 ring-slate-200";
  return (
    <span className={clsx("badge ring-1 ring-inset capitalize", cls)}>
      {status.replace(/_/g, " ")}
    </span>
  );
}
