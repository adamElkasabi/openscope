import type { Portfolio, Result, Coverage, Saved } from './pcaf.reference-models';
export const KEY = 'business_loans_unlisted_equity/reported';
export const PORTFOLIO: Portfolio = {
  schema_version: 2,
  name: 'Reference portfolio',
  reporting_date: '2025-12-31',
  currency: 'EUR',
  exposures: [{ id: 'REF-1', opaque: { source: 'Independent reference', amount: '12.50' } }],
  extension: { keep: true },
};
export const OTHER: Portfolio = { ...PORTFOLIO, name: 'Other reference', currency: 'USD' };
export const TEMPLATES: Record<string, Portfolio> = { [KEY]: PORTFOLIO, 'reference/other': OTHER };
export const COVERAGE: Coverage = {
  standard_edition: 'Reference PCAF edition',
  unsupported_asset_classes: ['Reference unsupported asset'],
  unsupported: ['Reference unsupported method'],
};
export const RESULT: Result = {
  schema_version: 2,
  standard_edition: 'Reference PCAF edition',
  total_financed_tco2e: 12.25,
  weighted_data_quality_score: null,
  weighted_scope3_data_quality_score: null,
  coverage: 0,
  scope3_coverage: null,
  financed_scope1_tco2e: 10,
  financed_scope2_tco2e: 2.25,
  financed_scope3_tco2e: 0,
  calculation_complete: false,
  basis: 'Reference basis',
  issues: [{ code: 'REF', exposure_id: 'REF-1', detail: 'Reference review issue' }],
  exclusions: [{ id: 'REF-X', outstanding_amount: 0, reason: 'Reference exclusion' }],
  by_asset_class: { reference: { coverage: 0 } },
  lines: [
    {
      id: 'REF-1',
      name: 'Reference exposure',
      method: 'reference_method',
      data_quality_score: 3,
      scope3_data_quality_score: null,
      attribution_factor: null,
      financed_scope1_tco2e: 10,
      financed_scope2_tco2e: 2.25,
      financed_scope3_tco2e: null,
      trace: ['Reference trace'],
      warnings: ['Reference warning'],
    },
  ],
};
export const SAVED: Saved = { id: 7, data: PORTFOLIO, result: RESULT };
export const LEGACY: Saved = {
  id: 9,
  data: {
    schema_version: 1,
    name: 'Historic reference',
    reporting_year: 2021,
    currency: 'GBP',
    unknown_legacy_field: { retain: 'exact' },
  },
  result: {
    ...RESULT,
    schema_version: 1,
    lines: [
      { ...RESULT.lines[0], method: undefined, attribution_factor: 0, financed_scope3_tco2e: 0 },
    ],
  },
};
