import type { components } from '../../../core/api/generated/schema';

/** Unchanged generated wire values, owned by their consuming feature. */
export type Run = components['schemas']['RunOut'];
export type RunLine = components['schemas']['RunLineOut'];
export type ReviewIn = components['schemas']['ReviewIn'];
export type Audit = components['schemas']['AuditOut'];
export type ExportOut = components['schemas']['ExportOut'];
export type Meta = components['schemas']['Meta'];
export type { Factor } from '../../factors/data-access/factor.models';
export type { InventoryUploadRequest } from '../../inventories/data-access/inventory.models';

export const STATUSES = ['needs_review', 'auto_accepted', 'reviewed', 'excluded'] as const;
export type ReviewAction = Pick<ReviewIn, 'action'> &
  Partial<Omit<ReviewIn, 'reviewer' | 'action'>>;
export interface ReviewSelection {
  run: Run;
  line: RunLine;
}
export interface ReviewActionRequest extends ReviewSelection {
  body: ReviewAction;
}
export type LedgerUploadValues = {
  name: string;
  threshold: number;
  use_llm: boolean;
  currency?: string;
};
export interface LedgerUploadRequest {
  file: File;
  form: LedgerUploadValues;
}
