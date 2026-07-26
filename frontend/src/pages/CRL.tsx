import { useQuery } from "@tanstack/react-query";
import { Ban } from "lucide-react";
import { api } from "../api";

export default function CRL() {
  const { data } = useQuery({
    queryKey: ["crl"],
    queryFn: async () => (await api.get("/admin/crl")).data,
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Certificate Revocation List</h1>
        <p className="text-slate-500">
          Revoked certificates as of <span className="font-mono">{data?.generated_at ? new Date(data.generated_at).toLocaleString() : "…"}</span>.
        </p>
      </div>

      {!data?.entries?.length ? (
        <div className="card p-10 text-center">
          <Ban className="h-10 w-10 mx-auto text-slate-300" />
          <div className="mt-3 font-medium text-slate-700">CRL is empty</div>
          <div className="text-sm text-slate-500">No certificates have been revoked.</div>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <table className="w-full">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="text-left font-medium px-4 py-2.5">Serial number</th>
                <th className="text-left font-medium px-4 py-2.5">User</th>
                <th className="text-left font-medium px-4 py-2.5">Revoked at</th>
                <th className="text-left font-medium px-4 py-2.5">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.entries.map((e: any) => (
                <tr key={e.serial_number}>
                  <td className="px-4 py-3 font-mono text-xs">{e.serial_number}</td>
                  <td className="px-4 py-3 text-sm">{e.user}</td>
                  <td className="px-4 py-3 text-sm">{new Date(e.revoked_at).toLocaleString()}</td>
                  <td className="px-4 py-3 text-sm">{e.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
