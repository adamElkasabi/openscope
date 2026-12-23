import type { InventorySummary } from '../../inventories/data-access/inventory.models';
export interface SupplierRequest {
  id: number;
  supplier: string;
  email: string;
  reporting_year: number;
  expires_at: number;
  status: string;
  version: number;
  current_submission_id: number | null;
  delivery_status: string;
  submission: {
    scope1_tco2e: number;
    scope2_location_tco2e: number;
    scope3_tco2e: number | null;
    methodology: string;
    contact_name: string;
    evidence_url: string | null;
    assured: boolean;
  } | null;
  review: { reviewer: string; note: string } | null;
}
export interface Evidence {
  id: string;
  filename: string;
  status: string;
  sha256: string;
  size_bytes: number;
}
export interface History {
  id: number;
  kind: string;
  actor: string;
  occurred_at: string;
  data: Record<string, unknown>;
}
export interface Preview {
  preview_token: string;
  allocated_tco2e: number;
  removed_tco2e: number;
  delta_tco2e: number;
  warnings: string[];
}
export interface Applied {
  inventory_id: number;
  incorporation_event_id: number;
}

export interface InvitationDraft {
  supplier: string;
  email: string;
  reporting_year: number;
  expires_in_days: number;
  delivery: string;
}
export type InventoryOption = Pick<InventorySummary, 'id' | 'name' | 'reporting_year'>;
export interface ReviewInput {
  decision: string;
  note: string;
  submission_id: number | null;
  expected_version: number;
}
