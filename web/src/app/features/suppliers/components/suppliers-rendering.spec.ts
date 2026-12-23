import { configure, workspace, verify } from '../testing/suppliers.harness';
import {
  REQUEST,
  ACCEPTED,
  CLEAN,
  QUARANTINED,
  EVENTS,
  PREVIEW,
} from '../testing/suppliers.fixtures';
describe('Independent original supplier workspace markup', () => {
  beforeEach(() => configure(true));
  afterEach(verify);
  it('keeps invitation privacy/delivery and accounting/evidence caveats', async () => {
    const { el } = await workspace();
    for (const text of [
      'Supplier engagement',
      'Manual mode sends no email',
      'Resending rotates the capability',
      'Assurance is supplier-reported',
      'Acceptance alone never changes inventory totals',
      'Review/history cannot be edited',
    ])
      expect(el.textContent).toContain(text);
  });
  it('distinguishes missing Scope 3 from measured zero and renders immutable reviewer history', async () => {
    const { state, fixture, el } = await workspace();
    expect(el.textContent).toContain('Not supplied');
    expect(el.textContent).toContain('Reference immutable review');
    state.requests.set([{ ...REQUEST, submission: { ...REQUEST.submission!, scope3_tco2e: 0 } }]);
    await fixture.whenStable();
    expect(el.textContent).not.toContain('Not supplied');
    expect(el.textContent).toContain('Scope 3: 0');
  });
  it('retains note/status/busy gating and one-time link dismissal', async () => {
    const { state, fixture, el } = await workspace();
    const accept = () =>
      [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Accept data')!;
    expect(accept().disabled).toBe(true);
    const note = el.querySelector('textarea')!;
    note.value = ' Raw DOM note ';
    note.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.notes[17]).toBe(' Raw DOM note ');
    expect(accept().disabled).toBe(false);
    state.busy.set(true);
    state.link.set('private synthetic link');
    await fixture.whenStable();
    expect(accept().disabled).toBe(true);
    [...el.querySelectorAll('button')]
      .find((b) => b.textContent?.trim() === 'Dismiss link')!
      .click();
    await fixture.whenStable();
    expect(state.link()).toBe('');
  });
  it('shows only clean evidence download, incorporation history/reversal and exact stale-preview gating', async () => {
    const { state, fixture, el } = await workspace([ACCEPTED]);
    state.selected.set(ACCEPTED);
    state.files.set([CLEAN, QUARANTINED]);
    state.history.set(EVENTS);
    state.allocationRequest.set(ACCEPTED);
    state.allocationText = '{}';
    state.previewInput = '{}';
    state.preview.set(PREVIEW);
    await fixture.whenStable();
    expect(
      [...el.querySelectorAll('button')]
        .filter((b) => b.textContent?.trim().startsWith('Download'))
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Download reference-report.txt']);
    for (const text of [
      'Retained history',
      'Prepare reversal of #31',
      'Reference allocation warning',
      'Company-level allocation is not a product footprint',
      'original remains unchanged',
    ])
      expect(el.textContent).toContain(text);
    const apply = [...el.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'Apply reviewed preview',
    )!;
    expect(apply.disabled).toBe(false);
    const editor = el.querySelector<HTMLTextAreaElement>('[name=allocation-json]')!;
    editor.value = '{} ';
    editor.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(apply.disabled).toBe(true);
  });
  it('keeps empty request presentation', async () => {
    const { el } = await workspace([]);
    expect(el.textContent).toContain('No supplier requests yet.');
  });
});
