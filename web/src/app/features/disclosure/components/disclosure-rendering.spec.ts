import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DisclosurePage } from '../pages/disclosure';
import { INVENTORIES, REPORT } from '../testing/disclosure.fixtures';
describe('disclosure independent original rendered contracts', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  async function boot(empty = false) {
    const fixture = TestBed.createComponent(DisclosurePage),
      http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
    http.expectOne('/api/inventories').flush(empty ? [] : INVENTORIES);
    await fixture.whenStable();
    if (!empty) http.expectOne((r) => r.url === '/api/inventories/7/disclosure').flush(REPORT);
    await fixture.whenStable();
    return { fixture, http, el: fixture.nativeElement as HTMLElement };
  }
  it('renders exact null/zero/number/comparative formats and grouped sections', async () => {
    const { el } = await boot();
    const rows = [...el.querySelectorAll('tbody tr')];
    const numeric = rows.filter((r) => r.querySelector('td'));
    expect(
      numeric.map((r) => [...r.querySelectorAll('td')].slice(2).map((c) => c.textContent?.trim())),
    ).toEqual([
      ['100.0', '50.0', '0.0', '-100.0%', '-100.0%'],
      ['', '0.0', '12.3', '', '+12.3%'],
      ['-2.0', '', '', '0.0%', ''],
    ]);
    expect(el.textContent).toContain('E1-6 · Gross Scopes 1, 2, 3 and total GHG emissions');
    expect(el.textContent).toContain('E1-5 · Energy consumption and mix');
    expect(el.textContent).toContain('Custom section');
    expect(numeric[0].classList.contains('font-semibold')).toBe(true);
    expect(numeric[1].classList.contains('font-semibold')).toBe(true);
    expect(numeric[2].classList.contains('font-semibold')).toBe(false);
  });
  it('renders original blocker/warning/info labels, basis, export format order and readiness', async () => {
    const { el } = await boot();
    expect(el.textContent).toContain('1 blocker');
    for (const text of ['Blocker.', 'Warning.', 'Note.', 'Reference basis of preparation'])
      expect(el.textContent).toContain(text);
    const links = [...el.querySelectorAll<HTMLAnchorElement>('a[download]')];
    expect(links.map((a) => a.textContent?.trim())).toEqual(['CSV', 'Markdown', 'JSON']);
    expect(links.map((a) => new URL(a.href).searchParams.get('format'))).toEqual([
      'csv',
      'md',
      'json',
    ]);
    expect(links.every((a) => a.getAttribute('download') === '')).toBe(true);
  });
  it('keeps loaded-empty precedence and the original overview navigation link', async () => {
    const { el } = await boot(true);
    expect(el.textContent).toContain('Nothing to disclose yet');
    expect(el.textContent).not.toContain('Climate disclosure');
    expect(el.querySelector('a')?.getAttribute('href')).toBe('/overview');
  });
  it('turns blank number inputs into null and zero into a retained numeric query', async () => {
    const { fixture, http, el } = await boot();
    const input = el.querySelector<HTMLInputElement>('input[type=number]')!;
    input.value = '0';
    input.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    let req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(req.request.params.get('net_revenue')).toBe('0');
    expect(req.request.params.has('revenue_currency')).toBe(false);
    req.flush(REPORT);
    input.value = '';
    input.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(req.request.params.has('net_revenue')).toBe(false);
    req.flush(REPORT);
  });
  it('uppercases currency without trimming and hides ESRS controls on IFRS S2 switch', async () => {
    const { fixture, http, el } = await boot();
    const revenue = el.querySelector<HTMLInputElement>('input[type=number]')!;
    revenue.value = '20';
    revenue.dispatchEvent(new Event('change'));
    const currency = el.querySelector<HTMLInputElement>('input[aria-label=Currency]')!;
    currency.value = ' usd ';
    currency.dispatchEvent(new Event('change'));
    await fixture.whenStable();
    let req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(req.request.params.get('revenue_currency')).toBe(' USD ');
    req.flush(REPORT);
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'IFRS S2')!.click();
    await fixture.whenStable();
    req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(req.request.params.keys()).toEqual(['framework']);
    expect(req.request.params.get('framework')).toBe('issb');
    req.flush({ ...REPORT, framework: 'issb' });
    await fixture.whenStable();
    expect(el.querySelector('input[aria-label=Currency]')).toBeNull();
    expect(el.textContent).not.toContain('Net revenue');
  });
});
