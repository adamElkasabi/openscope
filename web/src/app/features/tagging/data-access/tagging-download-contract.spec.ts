import {
  configure,
  boot,
  verify,
  validated,
  downloadSpies,
  blobError,
} from '../testing/tagging.harness';
import { VALIDATION } from '../testing/tagging.fixtures';
describe('Independent original XBRL download and asynchronous error contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('does not request an export before current successful validation or while busy', async () => {
    const { state, http } = await boot();
    state.download(false);
    validated(state, http);
    state.identifier = 'stale';
    state.download(true);
    state.identifier = '';
    state.busy.set(true);
    state.download(false);
    http.expectNone(() => true);
  });
  for (const bundle of [false, true])
    it(`downloads exact captured request parameters and blob with original filename/lifetime even after editing inputs: bundle=${bundle}`, async () => {
      const { state, http } = await boot();
      state.identifier = ' entity + & / é ';
      state.currency = 'EUR';
      state.netRevenue = 0;
      state.etsPercent = 0;
      validated(state, http);
      const expected = state.params(),
        s = downloadSpies();
      state.download(bundle);
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      const req = http.expectOne(
        (r) => r.url === '/api/inventories/7/disclosure/xbrl' + (bundle ? '/bundle' : ''),
      );
      expect(req.request.method).toBe('GET');
      expect(req.request.responseType).toBe('blob');
      for (const [k, v] of Object.entries(expected)) expect(req.request.params.get(k)).toBe(v);
      state.identifier = 'changed while downloading';
      const blob = new Blob(['reference instance or bundle']);
      req.flush(blob);
      expect(s.create).toHaveBeenCalledWith(blob);
      expect(s.click).toHaveBeenCalledOnce();
      const a = s.make.mock.results.find(
        (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
      )?.value as HTMLAnchorElement;
      expect(a.download).toBe('openscope-esrs.' + (bundle ? 'zip' : 'xbrl'));
      expect(a.href).toBe('blob:reference-tagging');
      expect(s.revoke).not.toHaveBeenCalled();
      const call = s.timer.mock.calls.find((c) => c[1] === 1000);
      expect(call).toBeDefined();
      if (typeof call?.[0] === 'function') call[0]();
      expect(s.revoke).toHaveBeenCalledWith('blob:reference-tagging');
      expect(state.busy()).toBe(false);
      expect(state.validation()).toEqual(VALIDATION);
      expect(state.isCurrent()).toBe(false);
    });
  it('clears validation and busy before asynchronously displaying a structured blob error detail', async () => {
    const { state, http } = await boot();
    validated(state, http);
    state.download(false);
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl')
      .flush(blobError('{"detail":"Reference blob rejection"}'), {
        status: 422,
        statusText: 'Invalid',
      });
    expect(state.busy()).toBe(false);
    expect(state.validation()).toBeNull();
    expect(state.error()).toBe('');
    await Promise.resolve();
    expect(state.error()).toBe('Reference blob rejection');
  });
  for (const kind of ['malformed', 'rejected'] as const)
    it(`uses the original fallback when blob JSON reading fails: ${kind}`, async () => {
      const { state, http } = await boot();
      validated(state, http);
      state.download(true);
      const blob =
        kind === 'malformed'
          ? blobError('not JSON')
          : blobError(Promise.reject(new Error('Reference read failure')));
      http
        .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/bundle')
        .flush(blob, { status: 500, statusText: 'Failed' });
      await Promise.resolve();
      expect(state.error()).toBe('XBRL export failed');
      expect(state.busy()).toBe(false);
      expect(state.validation()).toBeNull();
    });
  it('retains the original non-blob HTTP error fallback', async () => {
    const { state, http } = await boot();
    validated(state, http);
    state.download(false);
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl')
      .flush(null, { status: 409, statusText: 'Conflict' });
    expect(state.error()).toBe(
      'Http failure response for /api/inventories/7/disclosure/xbrl?taxonomy_id=esrs-set1-2024&entity_identifier=&entity_scheme=https://standards.iso.org/iso/17442: 409 Conflict',
    );
    expect(state.validation()).toBeNull();
    expect(state.busy()).toBe(false);
  });
  it('does not add a stale-input policy to delayed download-error parsing', async () => {
    const { state, http } = await boot();
    validated(state, http);
    let resolve: (text: string) => void = () => {};
    const pending = new Promise<string>((r) => (resolve = r));
    state.download(false);
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl')
      .flush(blobError(pending), { status: 422, statusText: 'Invalid' });
    state.identifier = 'new inputs';
    state.error.set('Newer error');
    resolve('{"detail":"Late original download error"}');
    await Promise.resolve();
    expect(state.error()).toBe('Late original download error');
  });
});
