import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Login from "./pages/Login";
import Register from "./pages/Register";
import AppShell from "./layout/AppShell";
import Dashboard from "./pages/Dashboard";
import Requests from "./pages/Requests";
import NewRequest from "./pages/NewRequest";
import RequestDetail from "./pages/RequestDetail";
import ApprovalQueue from "./pages/ApprovalQueue";
import Certificates from "./pages/Certificates";
import MyCertificate from "./pages/MyCertificate";
import AuditLog from "./pages/AuditLog";
import CRL from "./pages/CRL";

function Protected({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="grid h-screen place-items-center text-slate-500">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route
          path="/*"
          element={
            <Protected>
              <AppShell>
                <Routes>
                  <Route path="/" element={<Dashboard />} />
                  <Route path="/requests" element={<Requests />} />
                  <Route path="/requests/new" element={<NewRequest />} />
                  <Route path="/requests/:id" element={<RequestDetail />} />
                  <Route path="/approvals" element={<ApprovalQueue />} />
                  <Route path="/certificate" element={<MyCertificate />} />
                  <Route path="/admin/certificates" element={<Certificates />} />
                  <Route path="/admin/crl" element={<CRL />} />
                  <Route path="/admin/audit" element={<AuditLog />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </AppShell>
            </Protected>
          }
        />
      </Routes>
    </AuthProvider>
  );
}
