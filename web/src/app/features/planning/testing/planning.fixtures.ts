import type { Scenario, PathwayOut } from '../data-access/planning.models';
import type { TargetsOut } from '../data-access/planning.models';
import type { InventoryDetail } from '../data-access/planning.models';

/** Synthetic independent display/state reference; never a production fallback. */
export function inventory(id = 7): InventoryDetail {
  return {
    id,
    name: `Inventory ${id}`,
    created_at: '2025-12-31T12:00:00Z',
    source: 'upload',
    gwp_set: 'AR6',
    reporting_year: 2025,
    created_by: 'operator@example.test',
    line_items: 3,
    error_count: 0,
    total_tco2e: 30,
    analytics: {
      by_method: [],
      data_quality: [],
      errors: [],
      hotspots: [],
      totals: {
        total_tco2e: 30,
        scope1_tco2e: 10,
        scope2_location_tco2e: 12,
        scope2_market_tco2e: 5,
        scope3_tco2e: 15,
        data_quality_score: null,
        illustrative_factor_share: 0,
        line_items: 3,
        scope2_market_fallback_sites: [],
        scope3_by_category: [],
      },
    },
  };
}

export const SCENARIO: Scenario = {
  name: 'Reference scenario',
  currency: 'EUR',
  base_year: 2025,
  target_year: 2035,
  bau_growth: { '1': 0, '2': -0.01, '3': 0.02 },
  bau_growth_uncertainty: 0.01,
  target_rate_scope12: 0.042,
  target_rate_scope3: 0.025,
  discount_rate: 0.08,
  levers: [],
  simulations: 1000,
  seed: 42,
};
export const RESULT: PathwayOut = {
  base_tco2e: 30,
  bau: [30, 32],
  currency: 'EUR',
  levers: [],
  p10: [30, 14],
  p50: [30, 16],
  p90: [30, 18],
  pathway: [30, 16],
  pathway_scope12: [],
  pathway_scope3: [],
  probability_meets_target: 0.6,
  scope12: {
    base_tco2e: 20,
    gap_tco2e: 0,
    pathway_tco2e: 10,
    target_tco2e: 10,
    probability_meets_target: 0.5,
  },
  scope3: {
    base_tco2e: 10,
    gap_tco2e: 2,
    pathway_tco2e: 6,
    target_tco2e: 4,
    probability_meets_target: 0.3,
  },
  target: [30, 14],
  target_scope12: [],
  target_scope3: [],
  target_year_gap_tco2e: 2,
  target_year_tco2e: 16,
  years: [2025, 2035],
};
export const TARGETS: TargetsOut = {
  base_year: 2025,
  basis: ['Reference basis'],
  checks: [{ code: 'REFERENCE', level: 'blocker', message: 'Reference blocker' }],
  gases: ['CO2'],
  levers: [],
  reporting_year: 2025,
  scenario: 'Reference scenario',
  scope2_basis: 'market',
  target_year: 2035,
  targets: [],
  title: 'Reference targets',
};
