import type { Factor, FactorPage } from '../data-access/factor.models';

/** Independent synthetic wire values: no provider data or reference numbers are regenerated. */
export const ZERO_FACTOR: Factor = {
  activity_unit: 'kWh',
  co2e_kg: 0,
  factor_id: 'reference-zero',
  gases: { CO2: 99 },
  gwp_basis: 'AR6',
  name: 'Zero aggregate',
  notes: null,
  region: 'GB',
  scope: 2,
  scope2_method: 'location',
  scope3_category: null,
  source: 'Reviewed source',
  source_url: null,
  status: 'reviewed',
  year: 2025,
};
export const GAS_FACTOR: Factor = {
  ...ZERO_FACTOR,
  factor_id: 'reference-gases',
  name: 'Gas reference',
  co2e_kg: null,
  gases: { CO2: 1.23456, CH4: 0 },
  gwp_basis: null,
  scope: null,
  scope3_category: 4,
  status: 'illustrative',
  source: 'Synthetic provenance',
};
export const REFERENCE_PAGE: FactorPage = { items: [ZERO_FACTOR, GAS_FACTOR], total: 101 };
