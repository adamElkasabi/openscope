import type { components } from './generated/schema';

/** Types generated from the FastAPI OpenAPI spec (`npm run gen:api`). */
export type Schemas = components['schemas'];
export type Meta = Schemas['Meta'];
export type Run = Schemas['RunOut'];
export type RunLine = Schemas['RunLineOut'];
export type ReviewIn = Schemas['ReviewIn'];
export type Audit = Schemas['AuditOut'];
export type ExportOut = Schemas['ExportOut'];
export type DemoOut = Schemas['DemoOut'];
export type Scenario = Schemas['Scenario'];
export type Lever = Schemas['Lever'];
export type PathwayOut = Schemas['PathwayOut'];
export type DisclosureOut = Schemas['DisclosureOut'];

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
