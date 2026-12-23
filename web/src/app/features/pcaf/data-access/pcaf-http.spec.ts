import { configure, boot, verify } from '../testing/pcaf.harness';
import { PORTFOLIO, RESULT, SAVED, COVERAGE, KEY } from '../testing/pcaf.fixtures';
describe('PCAF original independent HTTP contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('starts the original three GETs with no body and keeps server key order/default template', async () => {
    const { state, initial } = await boot();
    expect(initial.map((r) => r.request.url)).toEqual([
      '/api/pcaf/methodology',
      '/api/pcaf/templates',
      '/api/pcaf/portfolios',
    ]);
    expect(initial.every((r) => r.request.method === 'GET' && r.request.body === null)).toBe(true);
    expect(state.coverage()).toEqual(COVERAGE);
    expect(state.templateNames()).toEqual([KEY, 'reference/other']);
    expect(state.selectedTemplate).toBe(KEY);
    expect(state.input).toBe(JSON.stringify(PORTFOLIO, null, 2));
    expect(state.saved()).toEqual([SAVED]);
  });
  it('posts the complete parsed portfolio including unknown fields without normalization for calculate', async () => {
    const { state, http } = await boot();
    state.input = JSON.stringify({
      ...PORTFOLIO,
      currency: ' EUR ',
      extension: { raw: [null, 0, false] },
    });
    state.calculate(false);
    const req = http.expectOne('/api/pcaf/calculate');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(JSON.parse(state.input));
    expect(req.request.params.keys()).toEqual([]);
    req.flush(RESULT);
    expect(state.result()).toEqual(RESULT);
  });
  it('posts a save to portfolios and refreshes the saved list only after success', async () => {
    const { state, http } = await boot();
    state.calculate(true);
    const req = http.expectOne('/api/pcaf/portfolios');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(PORTFOLIO);
    expect(state.busy()).toBe(true);
    req.flush(SAVED);
    expect(state.busy()).toBe(false);
    expect(state.result()).toEqual(RESULT);
    const list = http.expectOne('/api/pcaf/portfolios');
    expect(list.request.method).toBe('GET');
    list.flush([SAVED]);
  });
  it('keeps the existing saved list on refresh failure and surfaces its error', async () => {
    const { state, http } = await boot();
    state.refresh();
    http
      .expectOne('/api/pcaf/portfolios')
      .flush({ detail: 'Reference refresh failure' }, { status: 500, statusText: 'Failed' });
    expect(state.saved()).toEqual([SAVED]);
    expect(state.error()).toBe('Reference refresh failure');
  });
  it('surfaces template failure without inventing a fallback or preventing saved-list loading', async () => {
    const { state } = await boot({ templatesError: true });
    expect(state.error()).toBe('Reference templates failure');
    expect(state.input).toBe('');
    expect(state.templateNames()).toEqual([]);
    expect(state.saved()).toEqual([SAVED]);
  });
});
