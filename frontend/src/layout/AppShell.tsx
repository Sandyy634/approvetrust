import { NavLink, useLocation } from "react-router-dom";
import {
  ShieldCheck,
  LayoutDashboard,
  FileSignature,
  Inbox,
  KeyRound,
  FileBadge2,
  Users,
  ScrollText,
  Ban,
  LogOut,
  Plus,
  CheckCircle2,
  XCircle,
} from "lucide-react";
import { useAuth } from "../auth";
import clsx from "clsx";

export default function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const loc = useLocation();
  if (!user) return null;

  const isAdmin = user.role === "admin" || user.role === "ca";
  const isManager = user.role === "manager" || isAdmin;

  return (
    <div className="min-h-screen flex bg-slate-50">
      <aside className="w-64 shrink-0 border-r border-slate-200 bg-white flex flex-col">
        <div className="p-5 border-b border-slate-200">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 grid place-items-center rounded-xl bg-brand-600 text-white shadow-sm">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-slate-900 leading-tight">ApproveTrust</div>
              <div className="text-xs text-slate-500 leading-tight">PKI Approval System</div>
            </div>
          </div>
        </div>

        <nav className="p-3 flex-1 space-y-0.5">
          <Section label="Workspace">
            <Item to="/" icon={<LayoutDashboard className="h-4 w-4" />} label="Dashboard" />
            <Item to="/requests" icon={<FileSignature className="h-4 w-4" />} label="Requests" />
            <Item
              to="/requests/new"
              icon={<Plus className="h-4 w-4" />}
              label="New request"
            />
            {isManager && (
              <Item to="/approvals" icon={<Inbox className="h-4 w-4" />} label="Approval queue" />
            )}
          </Section>

          <Section label="Identity">
            <Item to="/certificate" icon={<KeyRound className="h-4 w-4" />} label="My certificate" />
          </Section>

          {isAdmin && (
            <Section label="CA / Admin console">
              <Item to="/admin/certificates" icon={<FileBadge2 className="h-4 w-4" />} label="Certificates" />
              <Item to="/admin/crl" icon={<Ban className="h-4 w-4" />} label="Revocation list" />
              <Item to="/admin/audit" icon={<ScrollText className="h-4 w-4" />} label="Audit log" />
            </Section>
          )}
        </nav>

        <div className="p-3 border-t border-slate-200">
          <button
            onClick={logout}
            className="btn-ghost w-full justify-start"
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 border-b border-slate-200 bg-white px-6 flex items-center justify-between">
          <Crumb path={loc.pathname} />
          <div className="flex items-center gap-3">
            <CertStatusChip status={user.certificate_status} />
            <div className="flex items-center gap-2.5 pl-3 border-l border-slate-200">
              <div className="h-8 w-8 rounded-full bg-brand-100 text-brand-700 grid place-items-center text-xs font-semibold">
                {user.full_name
                  .split(" ")
                  .map((s) => s[0])
                  .slice(0, 2)
                  .join("")
                  .toUpperCase()}
              </div>
              <div className="text-right">
                <div className="text-sm font-medium text-slate-900 leading-tight">{user.full_name}</div>
                <div className="text-xs text-slate-500 leading-tight capitalize">{user.role}</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-auto">
          <div className="max-w-7xl mx-auto p-6">{children}</div>
        </main>
      </div>
    </div>
  );
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="mb-4">
      <div className="px-3 mb-1.5 text-[11px] font-medium uppercase tracking-wide text-slate-400">
        {label}
      </div>
      <div className="space-y-0.5">{children}</div>
    </div>
  );
}

function Item({ to, icon, label }: { to: string; icon: React.ReactNode; label: string }) {
  return (
    <NavLink
      to={to}
      end={to === "/"}
      className={({ isActive }) =>
        clsx(
          "flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition",
          isActive
            ? "bg-brand-50 text-brand-700"
            : "text-slate-600 hover:bg-slate-50 hover:text-slate-900"
        )
      }
    >
      {icon}
      {label}
    </NavLink>
  );
}

function CertStatusChip({ status }: { status: string }) {
  const ok = status === "valid";
  return (
    <span
      className={clsx(
        "badge",
        ok
          ? "bg-emerald-50 text-emerald-700 ring-1 ring-inset ring-emerald-200"
          : "bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200"
      )}
    >
      {ok ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
      Certificate {status}
    </span>
  );
}

function Crumb({ path }: { path: string }) {
  const parts = path.split("/").filter(Boolean);
  const last = parts[parts.length - 1] ?? "dashboard";
  const title = last
    .replace(/[-_]/g, " ")
    .replace(/^./, (c) => c.toUpperCase());
  return (
    <div>
      <div className="text-xs text-slate-400">ApproveTrust</div>
      <div className="text-sm font-semibold text-slate-900">{path === "/" ? "Dashboard" : title}</div>
    </div>
  );
}
