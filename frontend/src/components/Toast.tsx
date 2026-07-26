import { createContext, useCallback, useContext, useState } from "react";
import { CheckCircle2, XCircle, Info } from "lucide-react";
import clsx from "clsx";

type Variant = "success" | "error" | "info";
interface ToastItem {
  id: number;
  text: string;
  variant: Variant;
}

interface Ctx {
  toast: (text: string, variant?: Variant) => void;
}

const ToastCtx = createContext<Ctx | undefined>(undefined);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const toast = useCallback((text: string, variant: Variant = "info") => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, text, variant }]);
    setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 4500);
  }, []);
  return (
    <ToastCtx.Provider value={{ toast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 space-y-2">
        {items.map((it) => (
          <div
            key={it.id}
            className={clsx(
              "flex items-center gap-2.5 rounded-xl bg-white px-4 py-3 shadow-soft border",
              it.variant === "success" && "border-emerald-200",
              it.variant === "error" && "border-rose-200",
              it.variant === "info" && "border-slate-200"
            )}
          >
            {it.variant === "success" && <CheckCircle2 className="h-5 w-5 text-emerald-600" />}
            {it.variant === "error" && <XCircle className="h-5 w-5 text-rose-600" />}
            {it.variant === "info" && <Info className="h-5 w-5 text-slate-500" />}
            <span className="text-sm text-slate-800">{it.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function useToast() {
  const c = useContext(ToastCtx);
  if (!c) throw new Error("useToast outside ToastProvider");
  return c;
}
