import type { components } from '../../../core/api/generated/schema';
type Schemas = components['schemas'];
export type InventorySummary = Schemas['InventoryOut'];
export type InventoryDetail = Schemas['InventoryDetail'];
export type Line = Schemas['LineOut'];
export interface InventoryUpload {
  name: string;
  gwp_set: string;
  reporting_year?: number | null;
  derive_cat3?: boolean;
}
export interface InventoryUploadRequest {
  file: File;
  form: InventoryUpload;
}
