import type { Scenario, Lever } from '../data-access/planning.models';
export function blankScenario(year: number): Scenario {
  return {
    name: 'My scenario',
    currency: 'USD',
    base_year: year,
    target_year: year + 10,
    bau_growth: { '1': 0, '2': 0, '3': 0 },
    bau_growth_uncertainty: 0.01,
    target_rate_scope12: 0.042,
    target_rate_scope3: 0.025,
    discount_rate: 0.08,
    levers: [],
    simulations: 1000,
    seed: 42,
  };
}

export function newLever(year: number, n: number): Lever {
  return {
    id: `lever-${n}`,
    name: 'New lever',
    selector: { text: '' },
    reduction: 0.5,
    reduction_low: 0.3,
    reduction_high: 0.7,
    start_year: year + 1,
    ramp_years: 2,
    capex: 0,
    annual_opex_change: 0,
    lifetime_years: 10,
    assumptions: '',
  };
}
