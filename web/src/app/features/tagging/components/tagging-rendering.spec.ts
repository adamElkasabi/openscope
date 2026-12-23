import { configure, boot, verify, validated } from '../testing/tagging.harness';
import { REPORT, VALIDATION, BLOCKED } from '../testing/tagging.fixtures';
describe('Independent original tagging rendered contracts', () => {
  beforeEach(() => configure(true));
  afterEach(verify);
  it('preserves taxonomy/legal/period/unit caveats, defaults and supported/unsupported options', async () => {
    const { el } = await boot();
    for (const text of [
      'ESRS XBRL tagging',
      'partial voluntary export, not filing compliance',
      'Calendar-year duration contexts only',
      'reporting year does not automatically select a version',
      'per million are rescaled',
      'explicit baseline dimension',
      'Reference supported taxonomy',
      'Reference unsupported reason',
      'EUR',
      'GBP',
    ])
      expect(el.textContent).toContain(text);
    expect(el.querySelector<HTMLInputElement>('[name=scheme]')!.value).toBe(
      'https://standards.iso.org/iso/17442',
    );
    expect(el.querySelector<HTMLSelectElement>('[name=inventory]')!.selectedIndex).toBe(0);
  });
  it('renders full mapping/period/dimension/unmapped/missing/coverage and limitation content without interpreting coverage as compliance', async () => {
    const { state, fixture, el } = await boot();
    state.report.set(REPORT);
    await fixture.whenStable();
    for (const text of [
      'Reference taxonomy edition',
      'reference-mapping-v1',
      '1 populated mapped rows / 9 source rows',
      '2 rows have a reviewed mapping',
      'Reference source-row denominator',
      'not an ESRS compliance percentage',
      'reference:EnergyConcept',
      'MWh per million',
      '0.000001',
      'current, prior, base',
      'Populated: none',
      'reference:SecondAxis: reference:SecondMember',
      'Reference unmapped reason',
      'Mapped but missing source data: Reference missing',
      'Reference export limitation',
    ])
      expect(el.textContent).toContain(text);
    expect(el.textContent!.indexOf('reference:SecondAxis')).toBeLessThan(
      el.textContent!.indexOf('reference:FirstAxis'),
    );
  });
  it('keeps passed/blocked headings, validation scope/caveats, warnings/errors and instance digest', async () => {
    const { state, fixture, http, el } = await boot();
    validated(state, http);
    await fixture.whenStable();
    for (const text of [
      'Supported-subset checks passed',
      'Reference supported-subset scope',
      'Independent Arelle/DTS/UTR checks are not run in this request',
      'filing compliance are not established',
      'Reference validation warning',
      'reference-instance-digest',
    ])
      expect(el.textContent).toContain(text);
    state.validation.set(BLOCKED);
    await fixture.whenStable();
    expect(el.textContent).toContain('Export blocked');
    expect(el.textContent).toContain('Reference validation blocker');
    expect(el.textContent).not.toContain('Instance SHA-256:');
  });
  it('identifier and scheme edits retain displayed validation but mark it stale without refreshing coverage', async () => {
    const { state, fixture, http, el } = await boot();
    validated(state, http);
    await fixture.whenStable();
    const field = el.querySelector<HTMLInputElement>('[name=identifier]')!;
    field.value = ' Changed entity ';
    field.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.identifier).toBe(' Changed entity ');
    expect(state.validation()).toEqual(VALIDATION);
    expect(el.textContent).toContain('Inputs changed. Validate again before download.');
    const downloads = [...el.querySelectorAll('button')].filter((b) =>
      b.textContent?.trim().startsWith('Download'),
    );
    expect(downloads.every((b) => b.disabled)).toBe(true);
    http.expectNone(() => true);
  });
  it('refresh-triggering selectors assign the native value before GET and clear prior validation', async () => {
    const { state, fixture, http, el } = await boot();
    validated(state, http);
    await fixture.whenStable();
    const prior = el.querySelector<HTMLSelectElement>('[name=prior]')!;
    prior.selectedIndex = 2;
    prior.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(state.priorId).toBe(6);
    expect(state.validation()).toBeNull();
    const req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    expect(req.request.params.get('prior_id')).toBe('6');
    req.flush(REPORT);
  });
  it('retains numeric blank/null versus zero, ETS percentage conversion and editable controls during busy', async () => {
    const { state, fixture, http, el } = await boot();
    state.inventoryId = 7;
    state.busy.set(true);
    await fixture.whenStable();
    const revenue = el.querySelector<HTMLInputElement>('[name=revenue]')!;
    revenue.value = '0';
    revenue.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.netRevenue).toBe(0);
    http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging').flush(REPORT);
    revenue.value = '';
    revenue.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.netRevenue).toBeNull();
    const req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging');
    expect(req.request.params.has('net_revenue')).toBe(false);
    req.flush(REPORT);
    expect(revenue.disabled).toBe(false);
    expect(el.querySelector<HTMLSelectElement>('[name=taxonomy]')!.disabled).toBe(false);
    expect([...el.querySelectorAll('button')].every((b) => b.disabled)).toBe(true);
  });
});
