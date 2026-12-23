export type { InventorySummary } from '../../inventories/data-access/inventory.models';
export interface Tagging {
  taxonomy: string;
  taxonomy_id: string;
  mapping_version: string;
  mapped: {
    key: string;
    concept: string;
    dimensions: Record<string, string>;
    source_unit: string;
    export_unit: string;
    scale: string;
    populated_periods: string[];
  }[];
  unmapped_details: { key: string; reason: string }[];
  missing_data: string[];
  coverage: {
    source_rows: number;
    mapped_rows: number;
    populated_mapped_rows: number;
    denominator: string;
  };
  limitations: string[];
}
export interface Validation {
  valid: boolean;
  scope: string;
  errors: string[];
  warnings: string[];
  xml_sha256: string | null;
  coverage: Tagging;
}
export interface Catalog {
  supported: { id: string; label: string }[];
  unsupported: { id: string; reason: string }[];
  supported_intensity_currencies: string[];
}
