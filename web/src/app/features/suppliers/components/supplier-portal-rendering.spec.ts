import { configure, portal, verify } from '../testing/suppliers.harness';
import { PORTAL, CLEAN } from '../testing/suppliers.fixtures';
describe('Independent original supplier portal markup', () => {
  beforeEach(() => configure(true));
  afterEach(verify);
  it('keeps memory-token, quarantine/size, missing/zero and accounting caveats', async () => {
    const { el } = await portal();
    for (const text of [
      'not browser storage',
      '5 MiB/file',
      '25 MiB/request',
      'Only scanned-clean documents',
      'clean scan is not assurance',
      'zero means measured zero',
      'Acceptance does not automatically change',
      'Reference feedback',
    ])
      expect(el.textContent).toContain(text);
  });
  it('shows attachment/download only for clean files and no withdraw for withdrawn files', async () => {
    const { el } = await portal();
    expect(
      [...el.querySelectorAll('button')]
        .map((b) => b.textContent?.trim())
        .filter((t) => t?.startsWith('Download')),
    ).toEqual(['Download reference-report.txt']);
    expect(
      [...el.querySelectorAll('button')]
        .map((b) => b.textContent?.trim())
        .filter((t) => t?.startsWith('Withdraw')),
    ).toEqual(['Withdraw reference-report.txt', 'Withdraw pending.txt']);
    expect(el.querySelectorAll('input[type=checkbox]:not([name])')).toHaveLength(1);
  });
  for (const status of ['accepted', 'submitted'])
    it(`keeps ${status} view-only form controls and status`, async () => {
      const { el } = await portal({ ...PORTAL, status });
      expect(el.querySelector('form')).toBeNull();
      expect(el.querySelector('input[type=file]')).toBeNull();
      expect(el.textContent).toContain(
        status === 'accepted'
          ? 'Your submission has been accepted.'
          : 'Your data has been submitted for review.',
      );
      expect(
        [...el.querySelectorAll('button')].some((b) => b.textContent?.includes('Download')),
      ).toBe(true);
    });
  it('retains number/null/checkbox/URL draft edits and upload/submit busy controls', async () => {
    const { state, fixture, el } = await portal();
    const scope = el.querySelector<HTMLInputElement>('[name=s1]')!;
    scope.value = '';
    scope.dispatchEvent(new Event('input'));
    const contact = el.querySelector<HTMLInputElement>('[name=contact]')!;
    contact.value = ' DOM contact ';
    contact.dispatchEvent(new Event('input'));
    const assured = el.querySelector<HTMLInputElement>('[name=assured]')!;
    assured.checked = true;
    assured.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(state.model.scope1_tco2e).toBeNull();
    expect(state.model.contact_name).toBe(' DOM contact ');
    expect(state.model.assured).toBe(true);
    const attach = el.querySelector<HTMLInputElement>('input[type=checkbox]:not([name])')!;
    attach.checked = false;
    attach.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    expect(state.model.evidence_ids).not.toContain(CLEAN.id);
    state.busy.set(true);
    await fixture.whenStable();
    expect(el.querySelector<HTMLInputElement>('input[type=file]')!.disabled).toBe(true);
    expect(el.textContent).toContain('Submitting…');
    expect(contact.disabled).toBe(false);
  });
  it('keeps empty evidence presentation', async () => {
    const { el } = await portal({ ...PORTAL, evidence: [] });
    expect(el.textContent).toContain('No evidence uploaded.');
  });
});
