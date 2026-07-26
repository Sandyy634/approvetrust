import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Plus, Search } from "lucide-react";
import { useState } from "react";
import { api, ApprovalRequestItem } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { SignatureStatus } from "../components/SignatureStatus";

export default function Requests() {
  const [filter, setFilter] = useState<string>("all");
  const [q, setQ] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["requests", "all"],
    queryFn: async () => (await api.get<{ requests: ApprovalRequestItem[] }>("/requests")).data.requests,
  });

  const items = (data ?? [])
    .filter((r) => filter === "all" || r.status === filter)
    .filter(
      (r) =>
        !q ||
        r.title.toLowerCase().includes(q.toLowerCase()) ||
        r.requester.username.toLowerCase().includes(q.toLowerCase())
    );

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Requests</h1>
          <p className="text-slate-500">Submit, track, and verify signed decisions.</p>
        </div>
        <Link to="/requests/new" className="btn-primary">
          <Plus className="h-4 w-4" />
          New request
        </Link>
      </div>

      <div className="card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search by title or requester…"
            className="input pl-9"
          />
        </div>
        <div className="flex items-center gap-1">
          {["all", "pending", "approved", "rejected", "changes_requested"].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-sm capitalize transition ${
                filter === f
                  ? "bg-brand-50 text-brand-700"
                  : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              {f.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      </div>

      <div className="card overflow-hidden">
        {isLoading ? (
          <div className="p-10 text-center text-slate-500">Loading…</div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center">
            <div className="text-slate-700 font-medium">No requests yet</div>
            <div className="text-sm text-slate-500 mt-1">Create your first request to get started.</div>
          </div>
        ) : (
          <table className="w-full">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <Th>Request</Th>
                <Th>Type</Th>
                <Th>Requester</Th>
                <Th>Status</Th>
                <Th>Signature</Th>
                <Th>Updated</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50">
                  <Td>
                    <Link to={`/requests/${r.id}`} className="font-medium text-slate-900 hover:text-brand-700">
                      {r.title}
                    </Link>
                    <div className="text-xs text-slate-500">#{r.id}</div>
                  </Td>
                  <Td className="capitalize text-slate-700">{r.type}</Td>
                  <Td>
                    <div className="text-slate-900">{r.requester.full_name}</div>
                    <div className="text-xs text-slate-500">@{r.requester.username}</div>
                  </Td>
                  <Td>
                    <StatusBadge status={r.status} />
                  </Td>
                  <Td>
                    {r.signature ? <SignatureStatus requestId={r.id} compact /> : <span className="text-xs text-slate-400">—</span>}
                  </Td>
                  <Td className="text-sm text-slate-500">{new Date(r.updated_at).toLocaleString()}</Td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function Th({ children }: { children: React.ReactNode }) {
  return <th className="text-left font-medium px-4 py-2.5">{children}</th>;
}
function Td({ children, className }: { children: React.ReactNode; className?: string }) {
  return <td className={`px-4 py-3 align-top ${className ?? ""}`}>{children}</td>;
}
