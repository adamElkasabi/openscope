import type { InventoryDetail } from '../data-access/inventory.models';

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
