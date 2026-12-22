import type { Run, RunLine, Audit } from '../data-access/classification.models';
import type { Factor } from '../data-access/classification.models';

/** Independent synthetic wire fixtures, not newly calculated financial expectations. */
export function run(id = 7, changes: Partial<Run> = {}): Run {
  return {
    id,
    name: `Reference run ${id}`,
    created_at: '2025-01-02T03:04:05Z',
    lines: 2,
    threshold: 0.85,
    used_llm: false,
    by_status: { needs_review: 2, auto_accepted: 0, reviewed: 0, excluded: 0 },
    spend_by_status: { needs_review: 12.5, auto_accepted: 0, reviewed: 0, excluded: 0 },
    llm_usage: {},
    ...changes,
  };
}
export function line(changes: Partial<RunLine> = {}): RunLine {
  return {
    account: '4000',
    account_name: 'Services',
    amount: 12.5,
    confidence: 0,
    currency: 'USD',
    date: null,
    decision: 'classify',
    description: 'Reference purchase',
    factor_id: 'F-1',
    line_id: 'L/1 ?',
    rationale: 'Independent rule',
    scope3_category: 1,
    source: 'rule',
    status: 'needs_review',
    supplier: 'Reference supplier',
    ...changes,
  };
}
export const AUDIT: Audit = {
  id: 1,
  action: 'override',
  before: { decision: 'classify', scope3_category: 1, factor_id: null },
  after: { decision: 'exclude' },
  line_id: 'L/1 ?',
  note: 'Reference note',
  reviewer: 'Prior reviewer',
  timestamp: '2025-01-02T03:04:05Z',
};
export const META = {
  llm_enabled: false,
  scope3_categories: [
    { value: 1, label: 'Goods' },
    { value: 4, label: 'Transport' },
  ],
};
export const FACTORS: Factor[] = [
  {
    activity_unit: 'USD',
    co2e_kg: 0,
    factor_id: 'F-1',
    gases: {},
    gwp_basis: 'AR6',
    name: 'Reference goods',
    notes: null,
    region: 'US',
    scope: 3,
    scope2_method: null,
    scope3_category: 1,
    source: 'Reference source',
    source_url: null,
    status: 'reviewed',
    year: 2025,
  },
  {
    activity_unit: 'USD',
    co2e_kg: 0,
    factor_id: 'F-4',
    gases: {},
    gwp_basis: 'AR6',
    name: 'Reference transport',
    notes: null,
    region: 'US',
    scope: 3,
    scope2_method: null,
    scope3_category: 4,
    source: 'Reference source',
    source_url: null,
    status: 'reviewed',
    year: 2025,
  },
];
