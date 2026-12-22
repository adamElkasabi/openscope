import type { components } from '../../../core/api/generated/schema';

/** Existing generated wire types; no invented provider/domain model. */
export type Factor = components['schemas']['FactorOut'];
export type FactorPage = components['schemas']['FactorPage'];
export const FACTOR_PAGE_SIZE = 50;

/** Existing query values and omission semantics, including explicit false/zero. */
export type FactorQuery = {
  search?: string;
  scope?: number | null;
  spend_only?: boolean;
  limit?: number;
  offset?: number;
};
