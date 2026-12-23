import type { Tagging, Validation, Catalog } from './tagging.reference-models';
export const INVENTORIES = [
  {
    id: 7,
    name: 'Reference current inventory',
    reporting_year: 2025,
    created_at: '2025-12-31T00:00:00Z',
    error_count: 0,
    gwp_set: 'AR6',
    line_items: 1,
    source: 'reference',
    total_tco2e: 0,
  },
  {
    id: 6,
    name: 'Reference prior inventory',
    reporting_year: 2024,
    created_at: '2024-12-31T00:00:00Z',
    error_count: 0,
    gwp_set: 'AR6',
    line_items: 1,
    source: 'reference',
    total_tco2e: 0,
  },
];
export const CATALOG: Catalog = {
  supported: [
    { id: 'esrs-set1-2024', label: 'Reference supported taxonomy' },
    { id: 'reference-other', label: 'Reference other taxonomy' },
  ],
  unsupported: [{ id: 'reference-unsupported', reason: 'Reference unsupported reason' }],
  supported_intensity_currencies: ['EUR', 'GBP'],
};
export const REPORT: Tagging = {
  taxonomy: 'Reference taxonomy edition',
  taxonomy_id: 'esrs-set1-2024',
  mapping_version: 'reference-mapping-v1',
  mapped: [
    {
      key: 'Reference energy',
      concept: 'reference:EnergyConcept',
      dimensions: {
        'reference:SecondAxis': 'reference:SecondMember',
        'reference:FirstAxis': 'reference:FirstMember',
      },
      source_unit: 'MWh per million',
      export_unit: 'MWh',
      scale: '0.000001',
      populated_periods: ['current', 'prior', 'base'],
    },
    {
      key: 'Reference missing',
      concept: 'reference:MissingConcept',
      dimensions: {},
      source_unit: 'tCO2e',
      export_unit: 'tCO2e',
      scale: '1',
      populated_periods: [],
    },
  ],
  unmapped_details: [{ key: 'Reference excluded row', reason: 'Reference unmapped reason' }],
  missing_data: ['Reference missing'],
  coverage: {
    source_rows: 9,
    mapped_rows: 2,
    populated_mapped_rows: 1,
    denominator: 'Reference source-row denominator',
  },
  limitations: ['Reference export limitation'],
};
export const VALIDATION: Validation = {
  valid: true,
  scope: 'Reference supported-subset scope',
  errors: [],
  warnings: ['Reference validation warning'],
  xml_sha256: 'reference-instance-digest',
  coverage: REPORT,
};
export const BLOCKED: Validation = {
  ...VALIDATION,
  valid: false,
  errors: ['Reference validation blocker'],
  xml_sha256: null,
};
export const BASE_PARAMS = {
  taxonomy_id: 'esrs-set1-2024',
  entity_identifier: '',
  entity_scheme: 'https://standards.iso.org/iso/17442',
};
