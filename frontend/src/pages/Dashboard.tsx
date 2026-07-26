import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight, FileSignature, Inbox, Users, ShieldCheck, Ban } from "lucide-react";
import { api, ApprovalRequestItem } from "../api";
import { useAuth } from "../auth";
import { StatusBadge } from "../components/StatusBadge";

export default function Dashboard() {
  const { user } = useAuth();
  const isAdmin = user!.role === "admin" || user!.role === "ca";
  const isManager = user!.role === "manager" || isAdmin;

  const myReqs = useQuery({
    queryKey: ["requests", "mine"],
    queryFn: async () => (await api.get<{ requests: ApprovalRequestItem[] }>("/requests?scope=mine")).data.requests,
  });
  const pending = useQuery({
    queryKey: ["requests", "pending"],
    enabled: isManager,
    queryFn: async () => (await api.get<{ requests: ApprovalRequestItem[] }>("/requests?scope=pending")).data.requests,
  });
  const adminStats = useQuery({
    queryKey: ["admin", "stats"],
    enabled: isAdmin,
    queryFn: async () => {
      const [users, certs, crl] = await Promise.all([
        api.get("/admin/users"),
        api.get("/admin/certificates"),
        api.get("/admin/crl"),
      ]);
      return {
        users: users.data.users.length,
        certs: certs.data.certificates.length,
        revoked: crl.data.entries.length,
      };
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Welcome back, {user!.full_name.split(" ")[0]}</h1>
        <p className="text-slate-500">
          {isAdmin
            ? "System overview, certificates, and audit at your fingertips."
            : isManager
            ? "Review and sign decisions on pending approval requests."
            : "Submit and track your approval requests."}
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <StatCard
          icon={<FileSignature className="h-5 w-5" />}
          label="My requests"
          value={myReqs.data?.length ?? "—"}
          to="/requests"
        />
        {isManager && (
          <StatCard
            icon={<Inbox className="h-5 w-5" />}
            label="Pending approvals"
            value={pending.data?.length ?? "—"}
            accent="amber"
            to="/approvals"
          />
        )}
        {isAdmin && (
          <>
            <StatCard
              icon={<Users className="h-5 w-5" />}
              label="Users"
              value={adminStats.data?.users ?? "—"}
              to="/admin/certificates"
            />
            <StatCard
              icon={<ShieldCheck className="h-5 w-5" />}
              label="Certificates issued"
              value={adminStats.data?.certs ?? "—"}
              to="/admin/certificates"
            />
            <StatCard
              icon={<Ban className="h-5 w-5" />}
              label="Revoked"
              value={adminStats.data?.revoked ?? "—"}
              accent="rose"
              to="/admin/crl"
            />
          </>
        )}
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <Panel title="Recent requests" link="/requests">
          <RecentList items={myReqs.data?.slice(0, 5) ?? []} empty="You haven't submitted any requests yet." />
        </Panel>
        {isManager && (
          <Panel title="Awaiting your signature" link="/approvals">
            <RecentList items={pending.data?.slice(0, 5) ?? []} empty="The approval queue is empty." />
          </Panel>
        )}
      </div>
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  to,
  accent,
}: {
  icon: React.ReactNode;
  label: string;
  value: number | string;
  to: string;
  accent?: "amber" | "rose";
}) {
  const aClass =
    accent === "amber"
      ? "bg-amber-100 text-amber-700"
      : accent === "rose"
      ? "bg-rose-100 text-rose-700"
      : "bg-brand-100 text-brand-700";
  return (
    <Link to={to} className="card p-5 hover:shadow-md transition group">
      <div className="flex items-center justify-between">
        <div className={`h-10 w-10 rounded-xl grid place-items-center ${aClass}`}>{icon}</div>
        <ArrowRight className="h-4 w-4 text-slate-300 group-hover:text-slate-500 transition" />
      </div>
      <div className="mt-4">
        <div className="text-3xl font-semibold text-slate-900">{value}</div>
        <div className="text-sm text-slate-500 mt-0.5">{label}</div>
      </div>
    </Link>
  );
}

function Panel({ title, link, children }: { title: string; link?: string; children: React.ReactNode }) {
  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-base font-semibold text-slate-900">{title}</h2>
        {link && (
          <Link to={link} className="text-sm text-brand-700 font-medium hover:underline">
            View all
          </Link>
        )}
      </div>
      {children}
    </div>
  );
}

function RecentList({ items, empty }: { items: ApprovalRequestItem[]; empty: string }) {
  if (!items.length) return <div className="text-sm text-slate-500 py-6 text-center">{empty}</div>;
  return (
    <div className="divide-y divide-slate-100">
      {items.map((it) => (
        <Link
          key={it.id}
          to={`/requests/${it.id}`}
          className="flex items-center justify-between py-3 hover:bg-slate-50 -mx-2 px-2 rounded-lg"
        >
          <div className="min-w-0">
            <div className="text-sm font-medium text-slate-900 truncate">{it.title}</div>
            <div className="text-xs text-slate-500 capitalize">
              {it.type} · {it.requester.full_name}
            </div>
          </div>
          <StatusBadge status={it.status} />
        </Link>
      ))}
    </div>
  );
}
