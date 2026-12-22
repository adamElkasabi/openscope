import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { ReviewPage } from './review';
import { AUDIT, FACTORS, META, line, run } from '../testing/classification.fixtures';
import type { RunLine } from '../data-access/classification.models';

describe('classification review route independent preflight contracts', () => {
  beforeEach(() => {
    localStorage.removeItem('openscope.reviewer');
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
  });
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    localStorage.removeItem('openscope.reviewer');
  });
  async function boot(
    id?: string,
    options: { empty?: boolean; pending?: boolean; lines?: RunLine[] } = {},
  ) {
    const fixture = TestBed.createComponent(ReviewPage);
    const http = TestBed.inject(HttpTestingController);
    if (id !== undefined) fixture.componentRef.setInput('runId', id);
    http.expectOne('/api/meta').flush(META);
    http.expectOne('/api/factors?spend_only=true&limit=2000').flush({ items: FACTORS, total: 2 });
    fixture.detectChanges();
    http.expectOne('/api/classification-runs').flush(options.empty ? [] : [run(), run(9)]);
    if (options.empty) {
      await fixture.whenStable();
      return { fixture, http, el: fixture.nativeElement as HTMLElement, pending: undefined };
    }
    const target = id === '9' ? 9 : 7;
    http.expectOne(`/api/classification-runs/${target}`).flush(run(target));
    http.expectOne(`/api/classification-runs/${target}/audit`).flush([AUDIT]);
    await fixture.whenStable();
    const pending = http.expectOne(`/api/classification-runs/${target}/lines?status=needs_review`);
    if (!options.pending) pending.flush(options.lines ?? [line()]);
    await fixture.whenStable();
    return { fixture, http, el: fixture.nativeElement as HTMLElement, pending };
  }
  function reviewer(el: HTMLElement, value: string) {
    const input = el.querySelector<HTMLInputElement>('#reviewer')!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
  }
  for (const id of [undefined, '9', 'missing']) {
    it(`requests explicit run or original first-run fallback: ${String(id)}`, async () => {
      const { el } = await boot(id);
      expect(
        [...el.querySelectorAll<HTMLSelectElement>('#run option')].map((option) => option.value),
      ).toEqual(['7', '9']);
      expect(el.textContent).toContain('Reference supplier');
      expect(el.textContent).toContain('0%');
      expect(el.textContent).toContain('cat 1 · — → exclude');
      expect(el.textContent).toContain('2025-01-02 03:04:05');
    });
  }
  it('keeps loaded-empty precedence and demo navigation numeric identifier', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const { fixture, http, el } = await boot(undefined, { empty: true });
    expect(el.textContent).toContain('No classification runs yet');
    el.querySelector('button')!.click();
    const req = http.expectOne('/api/demo');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({});
    req.flush({ run_id: 9, inventory_id: 7 });
    await fixture.whenStable();
    expect(navigate).toHaveBeenCalledWith(['/review', 9]);
  });
  it('persists the raw reviewer draft but sends the trimmed reviewer; accept refreshes run/audit/lines', async () => {
    const { fixture, http, el } = await boot();
    reviewer(el, ' Alice ');
    expect(localStorage.getItem('openscope.reviewer')).toBe(' Alice ');
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Accept')!.click();
    const req = http.expectOne('/api/classification-runs/7/lines/L%2F1%20%3F/review');
    expect(req.request.body).toEqual({ action: 'accept', reviewer: 'Alice', note: '' });
    req.flush(line());
    http.expectOne('/api/classification-runs/7').flush(run(7, { by_status: { reviewed: 1 } }));
    http.expectOne('/api/classification-runs/7/audit').flush([AUDIT]);
    await fixture.whenStable();
    http.expectOne('/api/classification-runs/7/lines?status=needs_review').flush([]);
    await fixture.whenStable();
    expect(el.textContent).toContain('Nothing here.');
  });
  it('rejects a blank reviewer without sending an action or clearing the table', async () => {
    const { fixture, http, el } = await boot();
    reviewer(el, '   ');
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Exclude')!.click();
    await fixture.whenStable();
    http.expectNone((r) => r.method === 'POST');
    expect(el.textContent).toContain('Enter your name as reviewer first');
    expect(el.textContent).toContain('Reference supplier');
  });
  it('preserves override draft defaults, factor trim, category order and failed-action retention', async () => {
    const { fixture, http, el } = await boot();
    reviewer(el, 'Alice');
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Override')!.click();
    await fixture.whenStable();
    const category = el.querySelector<HTMLSelectElement>('[aria-label="Scope 3 category"]')!;
    expect(category.value).toBe('1');
    category.value = '4';
    category.dispatchEvent(new Event('change'));
    const factor = el.querySelector<HTMLInputElement>('[aria-label="Emission factor"]')!;
    expect(factor.value).toBe('F-1');
    factor.value = ' F-4 ';
    factor.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect([...el.querySelectorAll('datalist option')].map((o) => o.getAttribute('value'))).toEqual(
      ['F-4', 'F-1'],
    );
    expect(el.querySelector('[role=status]')?.textContent).toContain('Reference transport');
    const note = el.querySelector<HTMLInputElement>('[aria-label="Note"]')!;
    note.value = ' raw note ';
    note.dispatchEvent(new Event('input'));
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    const req = http.expectOne('/api/classification-runs/7/lines/L%2F1%20%3F/review');
    expect(req.request.body).toEqual({
      action: 'override',
      scope3_category: 4,
      factor_id: 'F-4',
      note: ' raw note ',
      reviewer: 'Alice',
    });
    req.flush({ detail: 'Reference action failure' }, { status: 400, statusText: 'Bad Request' });
    await fixture.whenStable();
    expect(el.textContent).toContain('Reference action failure');
    expect(el.querySelector('form')).not.toBeNull();
    expect(note.value).toBe(' raw note ');
    http.expectNone('/api/classification-runs/7/audit');
  });
  it('cancels previous status request and keeps the existing navigation string identifier', async () => {
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const { fixture, http, el, pending } = await boot(undefined, { pending: true });
    [...el.querySelectorAll<HTMLButtonElement>('[role=tab]')]
      .find((b) => b.textContent?.includes('Reviewed'))!
      .click();
    await fixture.whenStable();
    expect(pending?.cancelled).toBe(true);
    http
      .expectOne('/api/classification-runs/7/lines?status=reviewed')
      .flush([line({ source: 'reviewer' })]);
    await fixture.whenStable();
    expect([...el.querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Accept')).toBe(
      false,
    );
    const select = el.querySelector<HTMLSelectElement>('#run')!;
    select.value = '9';
    select.dispatchEvent(new Event('change'));
    expect(navigate).toHaveBeenCalledWith(['/review', '9']);
  });
  it('unsubscribes the current line request when its actual route instance is destroyed', async () => {
    const { fixture, pending } = await boot(undefined, { pending: true });
    fixture.destroy();
    expect(pending?.cancelled).toBe(true);
  });
  for (const success of [true, false]) {
    it(`keeps export busy/name/navigation and ${success ? 'success' : 'failure'} projection`, async () => {
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const { fixture, http, el } = await boot();
      const button = [...el.querySelectorAll('button')].find((b) =>
        b.textContent?.includes('Export accepted'),
      )!;
      button.click();
      await fixture.whenStable();
      expect(button.disabled).toBe(true);
      const req = http.expectOne('/api/classification-runs/7/export');
      expect(req.request.body).toEqual({ name: 'Reference run 7 (spend-based)' });
      if (success) {
        req.flush({ inventory_id: 21, activities: 1, pending_lines: 0 });
        expect(navigate).toHaveBeenCalledWith(['/overview', 21]);
      } else {
        req.flush(
          { detail: 'Reference export failure' },
          { status: 400, statusText: 'Bad Request' },
        );
        await fixture.whenStable();
        expect(el.textContent).toContain('Reference export failure');
        expect(navigate).not.toHaveBeenCalled();
      }
      await fixture.whenStable();
      expect(button.disabled).toBe(false);
    });
  }
  it('keeps no-proposal/null confidence display and suppresses accept for an unclassified line', async () => {
    const { el } = await boot(undefined, {
      lines: [
        line({ factor_id: null, scope3_category: null, source: 'none', decision: 'unresolved' }),
      ],
    });
    expect(el.textContent).toContain('No proposal');
    expect([...el.querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Accept')).toBe(
      false,
    );
  });
});
