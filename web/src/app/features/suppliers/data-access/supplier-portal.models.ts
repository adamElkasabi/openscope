import type { Evidence } from './suppliers.models';
export interface Submission {
  scope1_tco2e: number | null;
  scope2_location_tco2e: number | null;
  scope2_market_tco2e: number | null;
  scope3_tco2e: number | null;
  methodology: string;
  evidence_url: string | null;
  contact_name: string;
  assured: boolean;
  period_start: string;
  period_end: string;
  boundary_description: string;
  reported_gwp_set: string;
  evidence_ids: string[];
}
export interface Portal {
  supplier: string;
  reporting_year: number;
  status: string;
  feedback: string | null;
  submission: Submission | null;
  evidence: Evidence[];
}
