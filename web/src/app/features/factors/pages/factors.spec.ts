import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FactorsPage } from './factors';
import { REFERENCE_PAGE } from '../testing/factor.fixtures';

/** Independent DOM/HTTP preflight contracts captured before extracting production owners. */
describe('factor route preservation contracts', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  function create() {
    const fixture = TestBed.createComponent(FactorsPage);
    const http = TestBed.inject(HttpTestingController);
    const initial = http.expectOne('/api/factors?limit=50&offset=0');
    return { fixture, http, initial, el: fixture.nativeElement as HTMLElement };
  }
  it('keeps the empty initial layout, range and pagination controls', async () => {
    const { fixture, initial, el } = create();
    initial.flush({ items: [], total: 0 });
    await fixture.whenStable();
    expect(el.textContent).toContain('No factors match.');
    expect(el.textContent).toContain('1–0');
    expect(el.querySelectorAll('button')[1].disabled).toBe(true);
    expect(el.querySelectorAll('button')[2].disabled).toBe(true);
  });
  it('keeps zero aggregate distinct from per-gas null and preserves provenance', async () => {
    const { fixture, initial, el } = create();
    initial.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    const rows = el.querySelectorAll('tbody tr');
    expect(rows[0].textContent).toContain('0 kgCO₂e');
    expect(rows[0].textContent).toContain('GWP AR6');
    expect(rows[0].textContent).not.toContain('CO2 99');
    expect(rows[1].textContent).toContain('CO2 1.235 kg');
    expect(rows[1].textContent).toContain('CH4 0.000 kg');
    expect(rows[1].textContent).toContain('– · cat 4');
    expect(rows[1].textContent).toContain('Synthetic provenance');
    expect(rows[1].textContent).toContain('⚠ illustrative');
    expect(el.textContent).toContain('101 factors');
  });
  it('edits filters without fetching until submit and preserves whitespace', async () => {
    const { fixture, http, initial, el } = create();
    initial.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    const query = el.querySelector('input')!;
    query.value = ' diesel ';
    query.dispatchEvent(new Event('input'));
    const scope = el.querySelector('select')!;
    scope.value = '3';
    scope.dispatchEvent(new Event('change'));
    http.expectNone((r) => r.url === '/api/factors');
    const submit = new Event('submit', { cancelable: true });
    el.querySelector('form')!.dispatchEvent(submit);
    expect(submit.defaultPrevented).toBe(true);
    const request = http.expectOne((r) => r.url === '/api/factors');
    expect(request.request.params.get('search')).toBe(' diesel ');
    expect(request.request.params.get('scope')).toBe('3');
    expect(request.request.params.get('offset')).toBe('0');
    request.flush(REFERENCE_PAGE);
  });
  it('keeps previous/next offsets and does not clear rows while a request is pending', async () => {
    const { fixture, http, initial, el } = create();
    initial.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    el.querySelectorAll('button')[2].click();
    const next = http.expectOne('/api/factors?limit=50&offset=50');
    expect(el.textContent).toContain('Zero aggregate');
    next.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    expect(el.textContent).toContain('51–52');
    el.querySelectorAll('button')[1].click();
    http.expectOne('/api/factors?limit=50&offset=0').flush(REFERENCE_PAGE);
  });
  it('retains last successful rows/count/offset on failure, clearing only error on success', async () => {
    const { fixture, http, initial, el } = create();
    initial.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    el.querySelectorAll('button')[2].click();
    http
      .expectOne('/api/factors?limit=50&offset=50')
      .flush({ detail: 'Reference failure' }, { status: 400, statusText: 'Bad Request' });
    await fixture.whenStable();
    expect(el.textContent).toContain('Search failed.');
    expect(el.textContent).toContain('Reference failure');
    expect(el.textContent).toContain('Zero aggregate');
    expect(el.textContent).toContain('1–2');
    expect(el.textContent).toContain('101 factors');
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    http.expectOne('/api/factors?limit=50&offset=0').flush({ items: [], total: 0 });
    await fixture.whenStable();
    expect(el.textContent).not.toContain('Search failed.');
    expect(el.textContent).toContain('No factors match.');
  });
  it('preserves completion-order semantics for overlapping searches, without adding cancellation', async () => {
    const { fixture, http, initial, el } = create();
    initial.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    el.querySelectorAll('button')[2].click();
    const older = http.expectOne('/api/factors?limit=50&offset=50');
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    http.expectOne('/api/factors?limit=50&offset=0').flush({ items: [], total: 0 });
    older.flush(REFERENCE_PAGE);
    await fixture.whenStable();
    expect(el.textContent).toContain('51–52');
    expect(el.textContent).toContain('Zero aggregate');
  });
});
