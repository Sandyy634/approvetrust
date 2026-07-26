import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Send } from "lucide-react";
import { api } from "../api";
import { useToast } from "../components/Toast";

const TYPES = [
  { key: "leave", label: "Leave", fields: ["start_date", "end_date", "reason"] },
  { key: "expense", label: "Expense claim", fields: ["merchant", "currency", "category"] },
  { key: "purchase", label: "Purchase request", fields: ["supplier", "item", "justification"] },
  { key: "travel", label: "Travel", fields: ["destination", "start_date", "end_date", "purpose"] },
  { key: "overtime", label: "Overtime", fields: ["date", "hours", "reason"] },
];

export default function NewRequest() {
  const nav = useNavigate();
  const { toast } = useToast();
  const [type, setType] = useState(TYPES[0]);
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [details, setDetails] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const { data } = await api.post("/requests", {
        type: type.key,
        title,
        amount: amount ? Number(amount) : null,
        details,
      });
      toast(`Request #${data.request.id} submitted`, "success");
      nav(`/requests/${data.request.id}`);
    } catch (e: any) {
      toast(e?.response?.data?.error || "Failed to submit", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-semibold text-slate-900">New request</h1>
      <p className="text-slate-500 mb-6">
        Choose a request type and provide the relevant details. A manager will
        sign their decision with their private key.
      </p>

      <form onSubmit={submit} className="card p-6 space-y-5">
        <div>
          <label className="label">Type</label>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
            {TYPES.map((t) => (
              <button
                type="button"
                key={t.key}
                onClick={() => {
                  setType(t);
                  setDetails({});
                }}
                className={`px-3 py-2 rounded-xl text-sm border transition ${
                  type.key === t.key
                    ? "border-brand-500 bg-brand-50 text-brand-700"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="label">Title</label>
          <input
            className="input"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Short summary"
            required
          />
        </div>

        {(type.key === "expense" || type.key === "purchase") && (
          <div>
            <label className="label">Amount</label>
            <input
              className="input"
              type="number"
              step="0.01"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="0.00"
            />
          </div>
        )}

        <div className="grid sm:grid-cols-2 gap-4">
          {type.fields.map((f) => (
            <div key={f}>
              <label className="label capitalize">{f.replace(/_/g, " ")}</label>
              <input
                className="input"
                value={details[f] ?? ""}
                onChange={(e) => setDetails({ ...details, [f]: e.target.value })}
              />
            </div>
          ))}
        </div>

        <div className="flex justify-end">
          <button className="btn-primary" disabled={saving}>
            <Send className="h-4 w-4" />
            {saving ? "Submitting…" : "Submit request"}
          </button>
        </div>
      </form>
    </div>
  );
}
