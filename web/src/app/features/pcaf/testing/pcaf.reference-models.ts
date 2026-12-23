export interface Portfolio {
  schema_version?: number;
  name: string;
  reporting_year?: number;
  reporting_date?: string;
  currency: string;
  [key: string]: unknown;
}
export interface Result {
  schema_version?: number;
  standard_edition?: string;
  total_financed_tco2e: number;
  weighted_data_quality_score: number | null;
  weighted_scope3_data_quality_score?: number | null;
  coverage?: number | null;
  scope3_coverage: number | null;
  financed_scope1_tco2e: number;
  financed_scope2_tco2e: number;
  financed_scope3_tco2e: number;
  calculation_complete?: boolean;
  basis: string;
  issues?: { code: string; exposure_id: string; detail: string }[];
  exclusions?: { id: string; outstanding_amount: number; reason: string }[];
  by_asset_class?: Record<string, unknown>;
  lines: {
    id: string;
    name: string;
    method?: string;
    data_quality_score?: number;
    scope3_data_quality_score?: number | null;
    attribution_factor: number | null;
    financed_scope1_tco2e: number;
    financed_scope2_tco2e: number;
    financed_scope3_tco2e: number | null;
    trace: string[];
    warnings: string[];
  }[];
}
export interface Saved {
  id: number;
  data: Portfolio;
  result: Result;
}
export interface Coverage {
  standard_edition: string;
  unsupported_asset_classes: string[];
  unsupported: string[];
}
