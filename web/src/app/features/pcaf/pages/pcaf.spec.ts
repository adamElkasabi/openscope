import { configure, boot, verify, readBlob } from '../testing/pcaf.harness';
import { PORTFOLIO, OTHER, RESULT, SAVED, LEGACY, KEY } from '../testing/pcaf.fixtures';
import type { Saved } from '../testing/pcaf.reference-models';
describe('PCAF original independent state and snapshot contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('does not choose an arbitrary template when the selected key is absent', async () => {
    const { state } = await boot({ templates: { 'reference/other': OTHER } });
    expect(state.input).toBe('');
    expect(state.selectedTemplate).toBe(KEY);
    expect(state.templateNames()).toEqual(['reference/other']);
  });
  it('applying a known template resets result/error/snapshot but an unknown template is a no-op', async () => {
    const { state, http } = await boot();
    state.load(SAVED);
    state.input = 'draft';
    state.selectedTemplate = 'missing';
    state.useTemplate();
    expect(state.input).toBe('draft');
    expect(state.result()).toEqual(RESULT);
    state.selectedTemplate = 'reference/other';
    state.useTemplate();
    expect(state.input).toBe(JSON.stringify(OTHER, null, 2));
    expect(state.result()).toBeNull();
    expect(state.error()).toBe('');
    state.download();
    http.expectNone((r) => r.method === 'POST');
  });
  for (const input of ['{broken', 'null', '{}', '{"schema_version":1}', '{"schema_version":"2"}'])
    it(`rejects only the original local JSON/version checks: ${input}`, async () => {
      const { state, http } = await boot();
      state.load(SAVED);
      state.input = input;
      state.calculate(false);
      expect(state.error().length).toBeGreaterThan(0);
      expect(state.busy()).toBe(false);
      expect(state.result()).toEqual(RESULT);
      http.expectNone((r) => r.method === 'POST');
    });
  it('does not add local PCAF field validation beyond explicit numeric version 2', async () => {
    const { state, http } = await boot();
    state.input = '{"schema_version":2,"extra":"raw"}';
    state.calculate(false);
    const req = http.expectOne('/api/pcaf/calculate');
    expect(req.request.body).toEqual({ schema_version: 2, extra: 'raw' });
    req.flush({ detail: 'Reference server validation' }, { status: 422, statusText: 'Invalid' });
    expect(state.error()).toBe('Reference server validation');
    expect(state.result()).toBeNull();
  });
  for (const save of [false, true])
    it(`retains the earlier result while busy, then clears it on HTTP failure: save=${save}`, async () => {
      const { state, http } = await boot();
      state.load(SAVED);
      state.calculate(save);
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      expect(state.result()).toEqual(RESULT);
      http
        .expectOne(save ? '/api/pcaf/portfolios' : '/api/pcaf/calculate')
        .flush({ detail: 'Reference calculation failure' }, { status: 422, statusText: 'Invalid' });
      expect(state.busy()).toBe(false);
      expect(state.result()).toBeNull();
      expect(state.error()).toBe('Reference calculation failure');
      state.download();
    });
  it('loading a historic saved snapshot does not silently upgrade it or mutate the source', async () => {
    const { state, http } = await boot();
    const before = JSON.stringify(LEGACY);
    state.load(LEGACY);
    expect(state.input).toBe(JSON.stringify(LEGACY.data, null, 2));
    expect(state.result()).toBe(LEGACY.result);
    state.calculate(true);
    expect(state.error()).toContain('Legacy snapshots are view-only here');
    expect(state.result()).toBe(LEGACY.result);
    expect(JSON.stringify(LEGACY)).toBe(before);
    http.expectNone((r) => r.method === 'POST');
  });
  it('does not add cancellation/latest-wins semantics for overlapping calculations', async () => {
    const { state, http } = await boot();
    state.calculate(false);
    const first = http.expectOne('/api/pcaf/calculate');
    state.input = JSON.stringify(OTHER);
    state.calculate(false);
    const second = http.expectOne('/api/pcaf/calculate');
    second.flush({ ...RESULT, total_financed_tco2e: 99 });
    expect(first.cancelled).toBe(false);
    first.flush(RESULT);
    expect(state.result()).toEqual(RESULT);
    expect(state.busy()).toBe(false);
  });
  for (const kind of ['calculate', 'save', 'loaded'] as const)
    it(`downloads the captured ${kind} input/result rather than later editor edits`, async () => {
      const { state, http } = await boot();
      const source = PORTFOLIO;
      if (kind === 'loaded') {
        const saved: Saved = structuredClone(SAVED);
        state.load(saved);
        saved.data.name = 'Mutated saved source';
      } else {
        state.calculate(kind === 'save');
        state.input = JSON.stringify(OTHER);
        http
          .expectOne(kind === 'save' ? '/api/pcaf/portfolios' : '/api/pcaf/calculate')
          .flush(kind === 'save' ? { ...SAVED, data: OTHER } : RESULT);
        if (kind === 'save') http.expectOne('/api/pcaf/portfolios').flush([SAVED]);
      }
      state.input = 'not valid JSON anymore';
      const create = vi.fn<(blob: Blob) => string>(() => 'blob:pcaf-reference'),
        revoke = vi.fn<(url: string) => void>();
      vi.stubGlobal(
        'URL',
        Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }),
      );
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {}),
        make = vi.spyOn(document, 'createElement'),
        timer = vi.spyOn(globalThis, 'setTimeout');
      state.download();
      expect(create).toHaveBeenCalledOnce();
      expect(revoke).not.toHaveBeenCalled();
      const scheduled = timer.mock.calls.find((c) => c[1] === 1000);
      expect(scheduled).toBeDefined();
      const anchor = make.mock.results.find(
        (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
      )?.value as HTMLAnchorElement;
      expect(anchor.download).toBe('pcaf-input-result.json');
      expect(anchor.href).toBe('blob:pcaf-reference');
      expect(click).toHaveBeenCalledOnce();
      const blob = create.mock.calls[0][0];
      expect(blob.type).toBe('application/json');
      expect(JSON.parse(await readBlob(blob))).toEqual({ data: source, result: RESULT });
      if (typeof scheduled?.[0] === 'function') scheduled[0]();
      expect(revoke).toHaveBeenCalledWith('blob:pcaf-reference');
    });
  it('does not create a download without a result and a captured input', async () => {
    const { state } = await boot();
    const create = vi.fn<(blob: Blob) => string>();
    vi.stubGlobal('URL', Object.assign(class extends URL {}, { createObjectURL: create }));
    state.download();
    expect(create).not.toHaveBeenCalled();
  });
});
