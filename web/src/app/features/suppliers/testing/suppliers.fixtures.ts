import type { SupplierRequest, Evidence, History, Preview } from './suppliers.reference-models';
import type { Portal, Submission } from './supplier-portal.reference-models';
export const TOKEN = 'reference+capability';
export const REQUEST: SupplierRequest = {
  id: 17,
  supplier: 'Reference Steel',
  email: 'reference@example.invalid',
  reporting_year: 2025,
  expires_at: 1767225600,
  status: 'submitted',
  version: 4,
  current_submission_id: 23,
  delivery_status: 'manual',
  submission: {
    scope1_tco2e: 0,
    scope2_location_tco2e: 20,
    scope3_tco2e: null,
    methodology: 'Reference methodology',
    contact_name: 'Reference contact',
    evidence_url: null,
    assured: false,
  },
  review: { reviewer: 'Reference reviewer', note: 'Reference immutable review' },
};
export const ACCEPTED: SupplierRequest = { ...REQUEST, status: 'accepted' };
export const CLEAN: Evidence = {
  id: 'reference-file',
  filename: 'reference-report.txt',
  status: 'clean',
  sha256: 'reference-digest-not-real',
  size_bytes: 42,
};
export const QUARANTINED: Evidence = {
  ...CLEAN,
  id: 'quarantined',
  filename: 'pending.txt',
  status: 'quarantined',
};
export const WITHDRAWN: Evidence = {
  ...CLEAN,
  id: 'withdrawn',
  filename: 'withdrawn.txt',
  status: 'withdrawn',
};
export const EVENTS: History[] = [
  {
    id: 31,
    kind: 'inventory.incorporated',
    actor: 'Reference operator',
    occurred_at: '2025-12-31T12:00:00Z',
    data: { result_inventory_id: 41, reference: 'Retained history' },
  },
];
export const PREVIEW: Preview = {
  preview_token: 'reference-preview-token',
  allocated_tco2e: 12,
  removed_tco2e: 0,
  delta_tco2e: 12,
  warnings: ['Reference allocation warning'],
};
export const INVENTORIES = [
  { id: 3, name: 'Different year', reporting_year: 2024 },
  { id: 8, name: 'Matching year', reporting_year: 2025 },
  { id: 9, name: 'Second matching year', reporting_year: 2025 },
];
export const SUBMISSION: Submission = {
  scope1_tco2e: 0,
  scope2_location_tco2e: 20,
  scope2_market_tco2e: null,
  scope3_tco2e: null,
  methodology: 'Reference methodology',
  evidence_url: 'https://example.invalid/reference',
  contact_name: 'Reference contact',
  assured: false,
  period_start: '2025-01-01',
  period_end: '2025-12-31',
  boundary_description: 'Reference boundary',
  reported_gwp_set: 'AR5',
  evidence_ids: [CLEAN.id],
};
export const PORTAL: Portal = {
  supplier: 'Reference Steel',
  reporting_year: 2025,
  status: 'changes_requested',
  feedback: 'Reference feedback',
  submission: SUBMISSION,
  evidence: [CLEAN, QUARANTINED, WITHDRAWN],
};
