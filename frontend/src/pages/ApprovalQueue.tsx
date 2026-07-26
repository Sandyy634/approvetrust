import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Inbox } from "lucide-react";
import { api, ApprovalRequestItem } from "../api";
import { StatusBadge } from "../components/StatusBadge";

export default function ApprovalQueue() {
  const { data, isLoading } = useQuery({
    queryKey: ["requests", "pending-queue"],
    queryFn: async () =>
      (await api.get<{ requests: ApprovalRequestItem[] }>("/requests?scope=pending")).data.requests,
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Approval queue</h1>
        <p className="text-slate-500">Requests waiting for your digital signature.</p>
      </div>

      {isLoading ? (
        <div className="card p-10 text-center text-slate-500">Loading…</div>
      ) : !data?.length ? (
        <div className="card p-10 text-center">
          <Inbox className="h-10 w-10 mx-auto text-slate-300" />
          <div className="mt-3 font-medium text-slate-700">Inbox zero</div>
          <div className="text-sm text-slate-500">No requests are awaiting your decision.</div>
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {data.map((r) => (
            <Link key={r.id} to={`/requests/${r.id}`} className="card p-5 hover:shadow-md transition">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-xs text-slate-500 uppercase tracking-wide">
                    {r.type} · #{r.id}
                  </div>
                  <div className="font-medium text-slate-900 truncate">{r.title}</div>
                  <div className="text-xs text-slate-500 mt-1">
                    {r.requester.full_name} · {new Date(r.created_at).toLocaleString()}
                  </div>
                </div>
                <StatusBadge status={r.status} />
              </div>
              {r.amount !== null && (
                <div className="mt-3 text-sm text-slate-700">
                  Amount: <span className="font-medium">{r.amount.toFixed(2)}</span>
                </div>
              )}
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
