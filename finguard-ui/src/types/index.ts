// ── Auth ──────────────────────────────────────────────────────────────────────
export interface User {
  id: string;
  email: string;
  full_name: string | null;
  phone_number: string | null;
  role: "user" | "analyst" | "admin";
  mfa_enabled: boolean;
  is_verified: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name?: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  mfa_required: boolean;
  mfa_token: string | null;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface MFASetupResponse {
  secret: string;
  qr_code: string;
  provisioning_uri: string;
}

// ── Account ───────────────────────────────────────────────────────────────────
export interface Account {
  id: string;
  user_id: string;
  institution: string;
  account_type: "checking" | "savings" | "credit" | "investment";
  currency: string;
  risk_score: number | null;
  risk_level: RiskLevel | null;
  is_linked: boolean;
  last_synced_at: string | null;
  created_at: string;
}

export interface RiskScorePoint {
  score: number;
  risk_level: RiskLevel;
  scored_at: string;
  model_version: string | null;
}

export interface AccountRiskProfile {
  account_id: string;
  risk_score: number | null;
  risk_level: RiskLevel | null;
  score_history: RiskScorePoint[];
  transaction_count: number;
  flagged_transaction_count: number;
  open_alert_count: number;
}

// ── Transaction ───────────────────────────────────────────────────────────────
export type RiskLevel = "low" | "medium" | "high" | "critical";
export type TransactionStatus = "pending" | "completed" | "failed" | "reversed";
export type TransactionChannel = "online" | "atm" | "pos" | "wire" | "ach" | "p2p" | "unknown";

export interface Transaction {
  id: string;
  account_id: string;
  amount: string;
  currency: string;
  description: string | null;
  merchant_name: string | null;
  merchant_mcc: string | null;
  merchant_category: string | null;
  counterparty_name: string | null;
  location_lat: number | null;
  location_lon: number | null;
  location_city: string | null;
  location_country: string | null;
  channel: TransactionChannel;
  status: TransactionStatus;
  transaction_at: string;
  fraud_score: number | null;
  risk_level: RiskLevel | null;
  is_flagged: boolean;
  model_version: string | null;
  scored_at: string | null;
  is_fraud: boolean | null;
  external_id: string | null;
  created_at: string;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface TransactionListResponse {
  items: Transaction[];
  meta: PaginationMeta;
}

export interface TransactionSummary {
  total_count: number;
  total_amount: string;
  flagged_count: number;
  flagged_amount: string;
  avg_fraud_score: number | null;
  by_channel: Record<string, number>;
  by_risk_level: Record<string, number>;
  by_status: Record<string, number>;
}

export interface TransactionFilters {
  account_id?: string;
  status?: string;
  channel?: string;
  risk_level?: string;
  is_flagged?: boolean;
  min_amount?: number;
  max_amount?: number;
  merchant_name?: string;
  date_from?: string;
  date_to?: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

// ── Fraud / Prediction ────────────────────────────────────────────────────────
export interface FeatureContribution {
  feature: string;
  value: number;
  shap_contribution: number;
}

export interface PredictionRequest {
  account_id: string;
  amount: number;
  currency?: string;
  merchant_name?: string;
  merchant_mcc?: string;
  channel?: string;
  transaction_at: string;
  location_lat?: number;
  location_lon?: number;
  location_country?: string;
}

export interface PredictionResponse {
  transaction_id: string | null;
  account_id: string;
  fraud_score: number;
  risk_level: RiskLevel;
  recommended_action: "allow" | "review" | "block";
  top_features: FeatureContribution[];
  model_version: string;
  latency_ms: number;
  scored_at: string;
}

export interface ModelInfo {
  model_version: string;
  feature_count: number;
  feature_columns: string[];
  thresholds: Record<string, number>;
  status: "loaded" | "stub";
}

// ── Alert ─────────────────────────────────────────────────────────────────────
export type AlertSeverity = "critical" | "high" | "medium" | "low";
export type AlertStatus = "open" | "investigating" | "resolved" | "false_positive";
export type AlertType = "fraud" | "velocity" | "geo_anomaly" | "account_takeover" | "data_breach";

export interface Alert {
  id: string;
  transaction_id: string | null;
  account_id: string;
  severity: AlertSeverity;
  alert_type: AlertType;
  status: AlertStatus;
  assigned_to: string | null;
  assigned_at: string | null;
  rule_triggered: string | null;
  ml_score: number | null;
  model_version: string | null;
  resolved_at: string | null;
  resolution_reason: string | null;
  notes: string | null;
  notified_email: boolean;
  notified_sms: boolean;
  notified_push: boolean;
  created_at: string;
  updated_at: string;
}

export interface AlertListResponse {
  items: Alert[];
  meta: PaginationMeta;
}

export interface AlertStats {
  total: number;
  by_severity: Record<string, number>;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
  avg_resolution_hours: number | null;
}

// ── Analytics (derived from summary + trend data) ─────────────────────────────
export interface TrendPoint {
  date: string;
  total: number;
  flagged: number;
  avg_score: number;
}
