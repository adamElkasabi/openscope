import { configure, boot, verify, validated } from '../testing/tagging.harness';
import {
  INVENTORIES,
  CATALOG,
  BASE_PARAMS,
  REPORT,
  VALIDATION,
  BLOCKED,
} from '../testing/tagging.fixtures';
describe('Independent original tagging transport/state contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('starts independent inventory/catalog GETs without auto-selecting an inventory or deriving a taxonomy from reporting year', async () => {
    const { state, initial } = await boot();
    expect(initial.map((r) => [r.request.method, r.request.url, r.request.body])).toEqual([
      ['GET', '/api/inventories', null],
      ['GET', '/api/xbrl/taxonomies', null],
    ]);
    expect(state.inventories()).toEqual(INVENTORIES);
    expect(state.catalog()).toEqual(CATALOG);
    expect(state.inventoryId).toBeNull();
    expect(state.taxonomyId).toBe('esrs-set1-2024');
    expect(state.params()).toEqual(BASE_PARAMS);
    expect(state.canDownload()).toBeUndefined();
  });
  for (const key of ['inventoryError', 'catalogError'] as const)
    it(`preserves independent startup error semantics: ${key}`, async () => {
      const { state } = await boot({ [key]: true });
      expect(state.error()).toBe(
        key === 'inventoryError' ? 'Reference inventory failure' : 'Reference catalog failure',
      );
      expect(key === 'inventoryError' ? state.catalog() : state.inventories()).toEqual(
        key === 'inventoryError' ? CATALOG : INVENTORIES,
      );
    });
  it('retains exact raw parameter values/order and null-versus-zero/truthy optional rules', async () => {
    const { state } = await boot();
    Object.assign(state, {
      taxonomyId: ' raw taxonomy ',
      identifier: ' entity + & / é ',
      scheme: ' raw scheme ',
      priorId: 0,
      baseId: -2,
      netRevenue: 0,
      currency: ' eur ',
      etsPercent: 0,
    });
    expect(state.params()).toEqual({
      taxonomy_id: ' raw taxonomy ',
      entity_identifier: ' entity + & / é ',
      entity_scheme: ' raw scheme ',
      base_id: '-2',
      net_revenue: '0',
      revenue_currency: ' eur ',
      ets_share: '0',
    });
    state.priorId = 6;
    state.etsPercent = 12.5;
    expect(Object.keys(state.params())).toEqual([
      'taxonomy_id',
      'entity_identifier',
      'entity_scheme',
      'prior_id',
      'base_id',
      'net_revenue',
      'revenue_currency',
      'ets_share',
    ]);
    expect(state.params()['ets_share']).toBe('0.125');
    state.netRevenue = NaN;
    state.etsPercent = NaN;
    expect(state.params()['net_revenue']).toBe('NaN');
    expect(state.params()['ets_share']).toBe('NaN');
  });
  it('clears report/validation/error before a guarded refresh and invalidates an older coverage request even with no selected inventory', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.refresh();
    const old = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    state.report.set(REPORT);
    state.validation.set(VALIDATION);
    state.error.set('old');
    state.inventoryId = null;
    state.refresh();
    expect(state.report()).toBeNull();
    expect(state.validation()).toBeNull();
    expect(state.error()).toBe('');
    old.flush(REPORT);
    expect(state.report()).toBeNull();
    http.expectNone(() => true);
  });
  it('sends exact GET parameters including blank entity fields and preserves coverage sequence success/error suppression', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.refresh();
    const a = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    expect(a.request.method).toBe('GET');
    expect(a.request.params.keys()).toEqual(Object.keys(BASE_PARAMS));
    expect(a.request.params.get('entity_identifier')).toBe('');
    state.priorId = 6;
    state.refresh();
    const b = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    expect(b.request.params.get('prior_id')).toBe('6');
    b.flush(REPORT);
    a.flush({ detail: 'Outdated failure' }, { status: 500, statusText: 'Failed' });
    expect(state.report()).toEqual(REPORT);
    expect(state.error()).toBe('');
    state.refresh();
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging')
      .flush({ detail: 'Current coverage failure' }, { status: 422, statusText: 'Invalid' });
    expect(state.error()).toBe('Current coverage failure');
  });
  it('does not cancel overlapping coverage requests but ignores an older successful response', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.refresh();
    const a = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    state.refresh();
    const b = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    expect(a.cancelled).toBe(false);
    b.flush({ ...REPORT, taxonomy: 'Latest' });
    a.flush(REPORT);
    expect(state.report()?.taxonomy).toBe('Latest');
  });
  it('guards validation with no selected inventory without resetting existing error or busy', async () => {
    const { state, http } = await boot();
    state.error.set('Retained');
    state.validate();
    expect(state.error()).toBe('Retained');
    expect(state.busy()).toBe(false);
    http.expectNone(() => true);
  });
  it('validates with exact parameters, keeps earlier coverage while pending, and commits returned coverage/fingerprint on success', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.report.set(REPORT);
    state.validation.set(BLOCKED);
    state.error.set('Earlier');
    state.identifier = ' raw entity ';
    state.priorId = 6;
    state.etsPercent = 25;
    state.validate();
    expect(state.validation()).toBeNull();
    expect(state.report()).toEqual(REPORT);
    expect(state.busy()).toBe(true);
    expect(state.error()).toBe('');
    const req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation');
    expect(req.request.method).toBe('GET');
    expect(req.request.params.get('entity_identifier')).toBe(' raw entity ');
    expect(req.request.params.get('prior_id')).toBe('6');
    expect(req.request.params.get('ets_share')).toBe('0.25');
    req.flush(VALIDATION);
    expect(state.validation()).toEqual(VALIDATION);
    expect(state.report()).toEqual(REPORT);
    expect(state.busy()).toBe(false);
    expect(state.isCurrent()).toBe(true);
    expect(state.canDownload()).toBe(true);
  });
  for (const [field, value] of Object.entries({
    inventoryId: 8,
    priorId: 6,
    baseId: 6,
    taxonomyId: 'other',
    identifier: 'changed',
    scheme: 'other scheme',
    netRevenue: 0,
    currency: 'EUR',
    etsPercent: 0,
  }))
    it(`fingerprints ${field} exactly and restores current status when reverted without HTTP`, async () => {
      const { state, http } = await boot();
      validated(state, http);
      const before = state[field as keyof typeof state];
      Object.assign(state, { [field]: value });
      expect(state.isCurrent()).toBe(false);
      expect(state.canDownload()).toBe(false);
      Object.assign(state, { [field]: before });
      expect(state.isCurrent()).toBe(true);
      expect(state.canDownload()).toBe(true);
      http.expectNone(() => true);
    });
  it('displays blocked validation coverage but never enables download', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.validate();
    http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation').flush(BLOCKED);
    expect(state.validation()).toEqual(BLOCKED);
    expect(state.report()).toEqual(REPORT);
    expect(state.isCurrent()).toBe(true);
    expect(state.canDownload()).toBe(false);
  });
  for (const failure of [false, true])
    it(`suppresses a changed-fingerprint validation response but still clears busy: failure=${failure}`, async () => {
      const { state, http } = await boot();
      state.inventoryId = 7;
      state.validate();
      const req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation');
      state.identifier = 'different';
      if (failure) req.flush({ detail: 'Old failure' }, { status: 422, statusText: 'Invalid' });
      else req.flush(VALIDATION);
      expect(state.busy()).toBe(false);
      expect(state.validation()).toBeNull();
      expect(state.report()).toBeNull();
      expect(state.error()).toBe('');
    });
  it('retains original same-fingerprint completion ordering, including change-and-revert acceptance', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.validate();
    const a = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation');
    state.identifier = 'temporary';
    state.identifier = '';
    state.validate();
    const b = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation');
    b.flush(BLOCKED);
    expect(a.cancelled).toBe(false);
    a.flush(VALIDATION);
    expect(state.validation()).toEqual(VALIDATION);
    expect(state.canDownload()).toBe(true);
  });
  it('surfaces current validation errors without replacing existing report', async () => {
    const { state, http } = await boot();
    state.inventoryId = 7;
    state.report.set(REPORT);
    state.validate();
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation')
      .flush({ detail: 'Reference validation failure' }, { status: 422, statusText: 'Invalid' });
    expect(state.report()).toEqual(REPORT);
    expect(state.validation()).toBeNull();
    expect(state.busy()).toBe(false);
    expect(state.error()).toBe('Reference validation failure');
  });
});
