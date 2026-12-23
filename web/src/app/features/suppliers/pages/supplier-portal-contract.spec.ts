import {
  configure,
  portal,
  verify,
  uploadEvent,
  downloadSpies,
  expectDownload,
} from '../testing/suppliers.harness';
import { PORTAL, SUBMISSION, TOKEN, CLEAN } from '../testing/suppliers.fixtures';
describe('Independent original supplier portal contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('captures decoded fragment capability only in memory, scrubs hash preserving path/query/history state, and retains token for refresh', async () => {
    const storage = vi.spyOn(Storage.prototype, 'setItem'),
      { state, http, scrub } = await portal();
    expect(scrub).toHaveBeenCalledWith({ reference: true }, '', '/supplier-portal?keep=1');
    expect(location.hash).toBe('');
    state.refresh();
    const req = http.expectOne('/api/supplier-portal/request');
    expect(req.request.headers.get('Authorization')).toBe('Bearer ' + TOKEN);
    expect(req.request.urlWithParams).toBe('/api/supplier-portal/request');
    req.flush(PORTAL);
    expect(storage).not.toHaveBeenCalled();
  });
  for (const hash of ['', '#token=', '#other=value'])
    it(`rejects missing capability without network or history scrubbing: ${hash}`, async () => {
      const { state, http, scrub } = await portal(PORTAL, hash);
      expect(state.error()).toBe(
        'Open the complete private invitation link supplied by your customer.',
      );
      expect(state.portal()).toBeNull();
      expect(scrub).not.toHaveBeenCalled();
      http.expectNone(() => true);
    });
  it('initializes only non-null submitted fields and dates once; refresh never overwrites edited model or clears old messages', async () => {
    const { state, http } = await portal({
      ...PORTAL,
      submission: { ...SUBMISSION, period_start: '', scope1_tco2e: 0, evidence_url: null },
    });
    expect(state.model.scope1_tco2e).toBe(0);
    expect(state.model.scope3_tco2e).toBeNull();
    expect(state.model.assured).toBe(false);
    expect(state.model.period_start).toBe('');
    expect(state.evidenceUrl).toBe('');
    state.model.contact_name = 'Unsaved draft';
    state.error.set('Old error');
    state.notice.set('Old notice');
    state.refresh();
    http
      .expectOne('/api/supplier-portal/request')
      .flush({ ...PORTAL, submission: { ...SUBMISSION, contact_name: 'New server value' } });
    expect(state.model.contact_name).toBe('Unsaved draft');
    expect(state.error()).toBe('Old error');
    expect(state.notice()).toBe('Old notice');
  });
  it('uses reporting-year dates and exact original null/default fields for an invitation without a submission', async () => {
    const { state } = await portal({ ...PORTAL, status: 'invited', submission: null });
    expect(state.model).toEqual({
      scope1_tco2e: null,
      scope2_location_tco2e: null,
      scope2_market_tco2e: null,
      scope3_tco2e: null,
      methodology: '',
      evidence_url: null,
      contact_name: '',
      assured: false,
      period_start: '2025-01-01',
      period_end: '2025-12-31',
      boundary_description: '',
      reported_gwp_set: 'AR6',
      evidence_ids: [],
    });
  });
  for (const status of ['invited', 'changes_requested', 'submitted', 'accepted', 'revoked'])
    it(`retains exact editable status policy: ${status}`, async () => {
      const { state } = await portal({ ...PORTAL, status });
      expect(state.editable()).toBe(['invited', 'changes_requested'].includes(status));
    });
  it('de-duplicates attachment IDs in order and detaches only the chosen ID', async () => {
    const { state } = await portal();
    state.model.evidence_ids = ['first', 'second'];
    state.attach('first', true);
    state.attach('third', true);
    expect(state.model.evidence_ids).toEqual(['first', 'second', 'third']);
    state.attach('second', false);
    expect(state.model.evidence_ids).toEqual(['first', 'third']);
  });
  it('does nothing for an empty file selection', async () => {
    const { state, http } = await portal();
    state.error.set('Retained');
    state.upload(uploadEvent().event);
    expect(state.busy()).toBe(false);
    expect(state.error()).toBe('Retained');
    http.expectNone((r) => r.method === 'POST');
  });
  for (const success of [true, false])
    it(`uploads only the first file as multipart with Bearer token and resets input on completion: ${success}`, async () => {
      const { state, http } = await portal();
      const file = new File(['reference evidence'], 'report.txt', { type: 'text/plain' }),
        second = new File(['ignored'], 'second.txt');
      const { input, event } = uploadEvent([file, second]);
      const reset = vi.spyOn(input, 'value', 'set');
      state.upload(event);
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      const req = http.expectOne('/api/supplier-portal/evidence');
      expect(req.request.headers.get('Authorization')).toBe('Bearer ' + TOKEN);
      expect(req.request.body).toBeInstanceOf(FormData);
      expect([...req.request.body.keys()]).toEqual(['file']);
      expect(req.request.body.get('file')).toBe(file);
      if (success) {
        req.flush({});
        expect(state.notice()).toContain('Evidence quarantined.');
        http.expectOne('/api/supplier-portal/request').flush(PORTAL);
      } else {
        req.flush({ detail: 'Upload rejected' }, { status: 422, statusText: 'Invalid' });
        expect(state.error()).toBe('Upload rejected');
      }
      expect(state.busy()).toBe(false);
      expect(reset).toHaveBeenCalledWith('');
    });
  it('withdraws with token and empty body without changing busy; detaches then refreshes only after success', async () => {
    const { state, http } = await portal();
    state.withdraw(CLEAN);
    expect(state.busy()).toBe(false);
    const req = http.expectOne('/api/supplier-portal/evidence/reference-file/withdraw');
    expect(req.request.body).toEqual({});
    expect(req.request.headers.get('Authorization')).toBe('Bearer ' + TOKEN);
    req.flush({});
    expect(state.model.evidence_ids).not.toContain(CLEAN.id);
    http.expectOne('/api/supplier-portal/request').flush(PORTAL);
  });
  it('downloads through Authorization header, never capability URL/query, preserving blob filename and lifetime', async () => {
    const { state, http } = await portal(),
      s = downloadSpies();
    state.download(CLEAN);
    const req = http.expectOne('/api/supplier-portal/evidence/reference-file/download');
    expect(req.request.responseType).toBe('blob');
    expect(req.request.headers.get('Authorization')).toBe('Bearer ' + TOKEN);
    expect(req.request.urlWithParams).not.toContain('token');
    const blob = new Blob(['reference']);
    req.flush(blob);
    expectDownload(s, blob, CLEAN.filename);
  });
  for (const url of ['  https://example.invalid/reference  ', '   '])
    it(`submits exact model with only evidence URL trimmed/null-normalized: ${JSON.stringify(url)}`, async () => {
      const { state, http } = await portal();
      state.evidenceUrl = url;
      state.model.contact_name = ' Raw contact ';
      state.notice.set('Previous upload notice');
      state.submit();
      expect(state.busy()).toBe(true);
      const req = http.expectOne('/api/supplier-portal/request');
      expect(req.request.headers.get('Authorization')).toBe('Bearer ' + TOKEN);
      expect(req.request.body).toEqual({ ...state.model, evidence_url: url.trim() || null });
      expect(state.model.evidence_url).toBe(SUBMISSION.evidence_url);
      req.flush({});
      expect(state.busy()).toBe(false);
      expect(state.notice()).toBe('');
      http.expectOne('/api/supplier-portal/request').flush({ ...PORTAL, status: 'submitted' });
    });
  for (const action of ['refresh', 'submit', 'withdraw', 'download'] as const)
    it(`retains portal ${action} error semantics without retry or refresh`, async () => {
      const { state, http } = await portal();
      state.notice.set('Retained notice');
      if (action === 'withdraw' || action === 'download') state[action](CLEAN);
      else state[action]();
      const [req] = http.match(() => true);
      if (action === 'download') req.flush(null, { status: 409, statusText: 'Conflict' });
      else req.flush({ detail: 'Portal failed' }, { status: 409, statusText: 'Conflict' });
      expect(state.error()).toBe(
        action === 'download'
          ? 'Http failure response for /api/supplier-portal/evidence/reference-file/download: 409 Conflict'
          : 'Portal failed',
      );
      expect(state.busy()).toBe(false);
      expect(state.notice()).toBe('Retained notice');
      expect(state.portal()).toEqual(PORTAL);
      http.expectNone(() => true);
    });
  it('does not introduce latest-wins refresh semantics or draft reinitialization', async () => {
    const { state, http } = await portal();
    state.refresh();
    const a = http.expectOne('/api/supplier-portal/request');
    state.refresh();
    const b = http.expectOne('/api/supplier-portal/request');
    b.flush({ ...PORTAL, status: 'accepted' });
    a.flush(PORTAL);
    expect(state.portal()).toEqual(PORTAL);
  });
});
