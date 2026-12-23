import type { components } from '../../../core/api/generated/schema';
export type DisclosureOut = components['schemas']['DisclosureOut'];
export type Framework = 'esrs' | 'issb';
export type GridKey = 'grid_fossil' | 'grid_nuclear' | 'grid_renewable';
export type DisclosureFormat = 'csv' | 'md' | 'json';
export type DisclosureExports = Record<DisclosureFormat, string>;
export type { InventorySummary } from '../../inventories/data-access/inventory.models';
export interface DisclosureQuery {
  framework: 'esrs' | 'issb';
  prior_id?: number | null;
  base_id?: number | null;
  net_revenue?: number | null;
  revenue_currency?: string | null;
  ets_share?: number | null;
  grid_fossil?: number | null;
  grid_nuclear?: number | null;
  grid_renewable?: number | null;
}
