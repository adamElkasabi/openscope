import { configure, boot, verify } from '../testing/pcaf.harness';
import { RESULT, SAVED, LEGACY, KEY } from '../testing/pcaf.fixtures';
describe('PCAF original independent rendered contracts', () => {
  beforeEach(() => configure(true));
  afterEach(verify);
  it('renders exact methodology caveats and saved/default controls', async () => {
    const { el } = await boot();
    for (const text of [
      'Reference PCAF edition',
      'Reference unsupported asset',
      'Reference unsupported method',
      'synthetic',
      'not certification or complete-standard compliance',
      'Reference portfolio · 2025',
    ])
      expect(el.textContent).toContain(text);
    expect(el.querySelector<HTMLSelectElement>('select')?.value).toBe(KEY);
    expect(el.querySelector<HTMLTextAreaElement>('textarea')?.value).toContain('"extension"');
  });
  it('preserves legacy warning versus version 2 completion/review states', async () => {
    const { state, fixture, el } = await boot({ saved: [SAVED, LEGACY] });
    state.load(LEGACY);
    await fixture.whenStable();
    expect(el.textContent).toContain('Legacy snapshot: supplied-emissions arithmetic only.');
    expect(el.textContent).toContain('Historic reference · 2021');
    state.load(SAVED);
    await fixture.whenStable();
    expect(el.textContent).toContain('Coverage / review issues remain');
    expect(el.textContent).not.toContain('Legacy snapshot:');
    state.load({ ...SAVED, result: { ...RESULT, calculation_complete: true } });
    await fixture.whenStable();
    expect(el.textContent).toContain('Supported calculations complete');
  });
  it('renders null/zero quality, coverage, direct attribution and missing versus known-zero Scope 3 distinctly', async () => {
    const { state, fixture, el } = await boot();
    state.load(SAVED);
    await fixture.whenStable();
    for (const text of [
      '12.25 tCO₂e',
      'N/A',
      '0%',
      'direct financed estimate',
      'missing',
      'Reference trace',
      'Reference warning',
      'Reference review issue',
      'Reference exclusion',
      'Reference basis',
    ])
      expect(el.textContent).toContain(text);
    state.load(LEGACY);
    await fixture.whenStable();
    expect(el.textContent).toContain('legacy · attribution');
    expect(el.textContent).not.toContain('direct financed estimate');
    expect(el.textContent).not.toContain('missing');
  });
  it('uses actual editor and calculate intent, disables both calculate buttons while busy and keeps editor/template controls enabled', async () => {
    const { state, fixture, http, el } = await boot();
    const textarea = el.querySelector('textarea')!;
    textarea.value = JSON.stringify({ ...SAVED.data, name: 'Edited from DOM' });
    textarea.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.input).toContain('Edited from DOM');
    const buttons = [...el.querySelectorAll('button')].filter((b) =>
      b.textContent?.trim().startsWith('Calculate'),
    );
    buttons[0].click();
    await fixture.whenStable();
    expect(buttons.every((b) => b.disabled)).toBe(true);
    expect(textarea.disabled).toBe(false);
    expect(el.querySelector('select')!.disabled).toBe(false);
    const req = http.expectOne('/api/pcaf/calculate');
    expect(req.request.body.name).toBe('Edited from DOM');
    req.flush(RESULT);
    await fixture.whenStable();
    expect(buttons.every((b) => !b.disabled)).toBe(true);
  });
  it('keeps the original empty saved-list presentation', async () => {
    const { el } = await boot({ saved: [] });
    expect(el.textContent).toContain('No saved portfolios yet.');
  });
});
