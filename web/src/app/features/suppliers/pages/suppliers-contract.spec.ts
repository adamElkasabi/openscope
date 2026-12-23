import {
  configure,
  workspace,
  verify,
  downloadSpies,
  expectDownload,
} from '../testing/suppliers.harness';
import {
  REQUEST,
  ACCEPTED,
  CLEAN,
  EVENTS,
  PREVIEW,
  INVENTORIES,
} from '../testing/suppliers.fixtures';
describe('Independent original supplier workspace contracts', () => {
  beforeEach(() => configure());
  afterEach(verify);
  it('keeps original draft defaults and stale list/error retention on refresh', async () => {
    const { state, http } = await workspace();
    expect(state.model).toEqual({
      supplier: '',
      email: '',
      reporting_year: 2025,
      expires_in_days: 30,
      delivery: 'manual',
    });
    state.error.set('Earlier');
    state.refresh();
    http.expectOne('/api/supplier-requests').flush([ACCEPTED]);
    expect(state.error()).toBe('Earlier');
    state.refresh();
    http
      .expectOne('/api/supplier-requests')
      .flush({ detail: 'List failed' }, { status: 500, statusText: 'Failed' });
    expect(state.requests()).toEqual([ACCEPTED]);
    expect(state.error()).toBe('List failed');
  });
  it('invites with the exact untrimmed draft, clears one-time link before send and resolves origin only on success', async () => {
    const { state, http } = await workspace();
    state.model = {
      supplier: ' Raw supplier ',
      email: ' raw@example.invalid ',
      reporting_year: 2024,
      expires_in_days: 7,
      delivery: 'email',
    };
    state.link.set('old');
    state.notice.set('Retained notice');
    state.invite();
    expect(state.busy()).toBe(true);
    expect(state.link()).toBe('');
    const req = http.expectOne('/api/supplier-requests');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toBe(state.model);
    req.flush({ portal_path: '/supplier-portal#token=synthetic' });
    expect(state.link()).toBe(location.origin + '/supplier-portal#token=synthetic');
    expect(state.busy()).toBe(false);
    expect(state.notice()).toBe('Retained notice');
    http.expectOne('/api/supplier-requests').flush([REQUEST]);
  });
  for (const decision of ['accepted', 'changes_requested'])
    it(`reviews ${decision} with exact submission/version/note binding`, async () => {
      const { state, http } = await workspace();
      state.notes[17] = ' Note untrimmed ';
      state.review(REQUEST, decision);
      const req = http.expectOne('/api/supplier-requests/17/review');
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({
        decision,
        note: ' Note untrimmed ',
        submission_id: 23,
        expected_version: 4,
      });
      req.flush({});
      http.expectOne('/api/supplier-requests').flush([REQUEST]);
      expect(state.busy()).toBe(false);
    });
  it('revokes with an empty body and refreshes only after success', async () => {
    const { state, http } = await workspace();
    state.revoke(17);
    const req = http.expectOne('/api/supplier-requests/17/revoke');
    expect(req.request.body).toEqual({});
    req.flush({});
    http.expectOne('/api/supplier-requests').flush([]);
  });
  it('rotates delivery without clearing an earlier link while pending, then updates notice and refreshes', async () => {
    const { state, http } = await workspace();
    state.link.set('old');
    state.redeliver(17);
    expect(state.link()).toBe('old');
    const req = http.expectOne('/api/supplier-requests/17/delivery');
    expect(req.request.body).toEqual({ delivery: 'email', expires_in_days: 30 });
    req.flush({ portal_path: '/supplier-portal#token=rotated' });
    expect(state.link()).toBe(location.origin + '/supplier-portal#token=rotated');
    expect(state.notice()).toContain('old link invalidated');
    expect(state.busy()).toBe(false);
    http.expectOne('/api/supplier-requests').flush([REQUEST]);
  });
  for (const action of ['invite', 'review', 'revoke', 'redeliver'] as const)
    it(`preserves ${action} failure and no refresh`, async () => {
      const { state, http } = await workspace();
      state.error.set('Earlier');
      if (action === 'review') state.review(REQUEST, 'accepted');
      else if (action === 'revoke' || action === 'redeliver') state[action](17);
      else state.invite();
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      const [req] = http.match((r) => r.method === 'POST');
      req.flush({ detail: 'Reference mutation failed' }, { status: 409, statusText: 'Conflict' });
      expect(state.busy()).toBe(false);
      expect(state.error()).toBe('Reference mutation failed');
      http.expectNone('/api/supplier-requests');
    });
  it('inspects with independent evidence/history GETs, retaining original overlap completion order', async () => {
    const { state, http } = await workspace();
    state.inspect(REQUEST);
    const files = http.expectOne('/api/supplier-requests/17/evidence'),
      events = http.expectOne('/api/supplier-requests/17/history');
    state.inspect({ ...REQUEST, id: 18 });
    expect(state.files()).toEqual([]);
    expect(state.history()).toEqual([]);
    http.expectOne('/api/supplier-requests/18/evidence').flush([]);
    http.expectOne('/api/supplier-requests/18/history').flush([]);
    files.flush([CLEAN]);
    events.flush(EVENTS);
    expect(state.selected()?.id).toBe(18);
    expect(state.files()).toEqual([CLEAN]);
    expect(state.history()).toEqual(EVENTS);
  });
  it('downloads private workspace evidence as a blob with unchanged filename and delayed revocation', async () => {
    const { state, http } = await workspace(),
      s = downloadSpies();
    state.download(17, CLEAN);
    const req = http.expectOne('/api/supplier-requests/17/evidence/reference-file/download');
    expect(req.request.responseType).toBe('blob');
    expect(req.request.headers.has('Authorization')).toBe(false);
    const blob = new Blob(['reference']);
    req.flush(blob);
    expectDownload(s, blob, CLEAN.filename);
  });
  it('generates the exact allocation draft and first matching calendar-year inventory', async () => {
    const { state, http } = await workspace();
    state.allocate(ACCEPTED);
    http.expectOne('/api/inventories').flush(INVENTORIES);
    expect(state.inventories()).toEqual(INVENTORIES);
    expect(JSON.parse(state.allocationText)).toEqual({
      inventory_id: 8,
      submission_id: 23,
      category: 1,
      allocation_share: 0.1,
      allocation_basis: '',
      goods_boundary: '',
      period_start: '2025-01-01',
      period_end: '2025-12-31',
      scope2_basis: 'location_based',
      include_supplier_scope3: false,
      upstream_boundary_note: '',
      replace_activity_ids: [],
      approval_note: '',
    });
    expect(state.preview()).toBeNull();
  });
  it('keeps inventory zero fallback and preserves an old draft when inventory loading fails', async () => {
    const { state, http } = await workspace();
    state.allocate(ACCEPTED);
    http.expectOne('/api/inventories').flush([]);
    expect(JSON.parse(state.allocationText).inventory_id).toBe(0);
    state.allocationText = 'old draft';
    state.allocate(ACCEPTED);
    http
      .expectOne('/api/inventories')
      .flush({ detail: 'Inventory failed' }, { status: 500, statusText: 'Failed' });
    expect(state.allocationText).toBe('old draft');
    expect(state.error()).toBe('Inventory failed');
  });
  it('guards absent allocation and invalid JSON without clearing earlier preview or starting busy', async () => {
    const { state, http } = await workspace();
    state.previewAllocation();
    state.applyAllocation();
    state.allocationRequest.set(ACCEPTED);
    state.preview.set(PREVIEW);
    state.allocationText = '{broken';
    state.previewAllocation();
    expect(state.error()).toBe('Invalid allocation JSON');
    expect(state.preview()).toEqual(PREVIEW);
    expect(state.busy()).toBe(false);
    http.expectNone((r) => r.method === 'POST');
  });
  it('captures exact preview input, blocks stale apply including whitespace edits, then applies reviewed token and prepares reversal', async () => {
    const { state, http } = await workspace();
    state.allocationRequest.set(ACCEPTED);
    state.allocationText = ' {"inventory_id":8,"extension":{"raw":true}} ';
    const input = state.allocationText;
    state.previewAllocation();
    const req = http.expectOne('/api/supplier-requests/17/incorporation/preview');
    expect(req.request.body).toEqual({ inventory_id: 8, extension: { raw: true } });
    state.allocationText = input + ' ';
    req.flush(PREVIEW);
    expect(state.previewInput).toBe(input);
    state.applyAllocation();
    http.expectNone('/api/supplier-requests/17/incorporation');
    state.allocationText = input;
    state.applyAllocation();
    const apply = http.expectOne('/api/supplier-requests/17/incorporation');
    expect(apply.request.body).toEqual({
      inventory_id: 8,
      extension: { raw: true },
      preview_token: PREVIEW.preview_token,
    });
    apply.flush({ inventory_id: 41, incorporation_event_id: 31 });
    expect(state.preview()).toBeNull();
    expect(state.busy()).toBe(false);
    expect(state.notice()).toBe(
      'Created inventory snapshot #41; original unchanged. Incorporation event #31.',
    );
    expect(JSON.parse(state.reverseText)).toEqual({
      inventory_id: 41,
      incorporation_event_id: 31,
      reason: '',
    });
    http.expectOne('/api/supplier-requests/17/evidence').flush([CLEAN]);
    http.expectOne('/api/supplier-requests/17/history').flush(EVENTS);
    http.expectOne('/api/supplier-requests').flush([ACCEPTED]);
  });
  it('does not add local schema validation or latest-wins preview behavior', async () => {
    const { state, http } = await workspace();
    state.allocationRequest.set(ACCEPTED);
    state.allocationText = 'null';
    state.previewAllocation();
    const a = http.expectOne('/api/supplier-requests/17/incorporation/preview');
    expect(a.request.body).toBeNull();
    state.allocationText = '{}';
    state.previewAllocation();
    const b = http.expectOne('/api/supplier-requests/17/incorporation/preview');
    b.flush({ ...PREVIEW, delta_tco2e: 99 });
    a.flush(PREVIEW);
    expect(state.preview()).toEqual(PREVIEW);
    expect(state.previewInput).toBe('null');
  });
  it('prepares history reversal only with a selected request and preserves invalid JSON behavior', async () => {
    const { state, http } = await workspace();
    state.prepareReverse(EVENTS[0]);
    expect(state.reverseText).toBe('');
    state.reverse();
    state.selected.set(ACCEPTED);
    state.prepareReverse(EVENTS[0]);
    expect(JSON.parse(state.reverseText)).toEqual({
      inventory_id: 41,
      incorporation_event_id: 31,
      reason: '',
    });
    state.reverseText = '{broken';
    state.reverse();
    expect(state.error()).toBe('Invalid reversal JSON');
    expect(state.busy()).toBe(false);
    http.expectNone((r) => r.method === 'POST');
  });
  it('reverses with exact body, retains snapshots notice, clears editor and refreshes list before inspection', async () => {
    const { state, http } = await workspace();
    state.selected.set(ACCEPTED);
    state.prepareReverse(EVENTS[0]);
    state.reverseText = '{"inventory_id":55,"incorporation_event_id":31,"reason":" Raw reason "}';
    state.reverse();
    const req = http.expectOne('/api/supplier-requests/17/incorporation/reverse');
    expect(req.request.body).toEqual({
      inventory_id: 55,
      incorporation_event_id: 31,
      reason: ' Raw reason ',
    });
    req.flush({ inventory_id: 56 });
    expect(state.reverseText).toBe('');
    expect(state.notice()).toBe(
      'Created reversal inventory snapshot #56. Prior snapshots retained.',
    );
    expect(
      http
        .match(() => true)
        .map((r) => {
          r.flush(
            r.request.url.endsWith('evidence')
              ? [CLEAN]
              : r.request.url.endsWith('history')
                ? EVENTS
                : [ACCEPTED],
          );
          return r.request.url;
        }),
    ).toEqual([
      '/api/supplier-requests',
      '/api/supplier-requests/17/evidence',
      '/api/supplier-requests/17/history',
    ]);
  });
  for (const action of ['preview', 'apply', 'reverse'] as const)
    it(`keeps ${action} HTTP failure state and existing guards`, async () => {
      const { state, http } = await workspace();
      state.allocationRequest.set(ACCEPTED);
      state.allocationText = '{}';
      state.previewInput = '{}';
      state.preview.set(PREVIEW);
      state.selected.set(ACCEPTED);
      state.prepareReverse(EVENTS[0]);
      if (action === 'preview') state.previewAllocation();
      else if (action === 'apply') state.applyAllocation();
      else state.reverse();
      const [req] = http.match((r) => r.method === 'POST');
      req.flush({ detail: 'Allocation failed' }, { status: 422, statusText: 'Invalid' });
      expect(state.busy()).toBe(false);
      expect(state.error()).toBe('Allocation failed');
      expect(state.preview()).toEqual(action === 'preview' ? null : PREVIEW);
    });
});
