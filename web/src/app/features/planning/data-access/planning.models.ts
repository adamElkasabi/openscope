import type { components } from '../../../core/api/generated/schema';
export type Scenario = components['schemas']['Scenario'];
export type Lever = components['schemas']['Lever'];
export type PathwayOut = components['schemas']['PathwayOut'];
export type TargetsOut = components['schemas']['TargetsOut'];
export type TargetsFormat = 'md' | 'csv' | 'json';
export type {
  InventoryDetail,
  InventorySummary,
} from '../../inventories/data-access/inventory.models';
export interface ScenarioEdit {
  key: keyof Scenario;
  value: Scenario[keyof Scenario];
}
