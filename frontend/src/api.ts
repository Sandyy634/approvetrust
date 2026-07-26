import axios from "axios";

export const api = axios.create({
  baseURL: "/api",
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

export interface User {
  id: number;
  username: string;
  full_name: string;
  email: string;
  role: "employee" | "manager" | "admin" | "ca";
  certificate_serial: string | null;
  certificate_status: string;
  created_at: string;
}

export interface CertificateSummary {
  id: number;
  user_id: number;
  serial_number: string;
  issued_at: string;
  expires_at: string;
  status: "valid" | "revoked" | "expired";
  revoked_at: string | null;
  revocation_reason: string | null;
  username?: string;
  full_name?: string;
  role?: string;
}

export interface ApprovalRequestItem {
  id: number;
  requester: { id: number; username: string; full_name: string };
  type: string;
  title: string;
  details: Record<string, unknown>;
  amount: number | null;
  status: "pending" | "approved" | "rejected" | "changes_requested";
  created_at: string;
  updated_at: string;
  signature: SignatureItem | null;
}

export interface SignatureItem {
  id: number;
  decision: string;
  signer: { id: number; username: string; full_name: string };
  signature_b64: string;
  signed_payload: string;
  signer_cert_serial: string;
  signed_at: string;
  comment: string | null;
}

export interface VerifyResult {
  verified: boolean;
  signature_math_ok?: boolean;
  certificate_trusted_now?: boolean;
  certificate?: CertificateSummary;
  signed_payload?: Record<string, unknown>;
  payload_sha256?: string;
  signed_at?: string;
  signer?: { id: number; username: string; full_name: string };
  reason?: string;
}
