import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { UploadPage } from './upload';

describe('ledger upload route independent preflight contracts', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  for (const success of [true, false]) {
    it(`keeps the real ledger multipart, both-form busy/error state and ${success ? 'success route' : 'failure draft'}`, async () => {
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const fixture = TestBed.createComponent(UploadPage);
      const http = TestBed.inject(HttpTestingController);
      http.expectOne('/api/meta').flush({ llm_enabled: true });
      await fixture.whenStable();
      const el = fixture.nativeElement as HTMLElement;
      const forms = el.querySelectorAll('form');
      const form = forms[1];
      const text = form.querySelectorAll<HTMLInputElement>('input:not([type])');
      text[0].value = ' Draft ledger ';
      text[0].dispatchEvent(new Event('input'));
      text[1].value = 'eur';
      text[1].dispatchEvent(new Event('input'));
      const threshold = form.querySelector<HTMLInputElement>('[type=number]')!;
      threshold.value = '0';
      threshold.dispatchEvent(new Event('input'));
      const llm = form.querySelector<HTMLInputElement>('[type=checkbox]')!;
      llm.checked = true;
      llm.dispatchEvent(new Event('change'));
      const picker = form.querySelector<HTMLInputElement>('[aria-label="Ledger CSV"]')!;
      const file = new File(['supplier,amount\nReference,12.5'], 'ledger.csv');
      Object.defineProperty(picker, 'files', { value: [file] });
      picker.dispatchEvent(new Event('change'));
      await fixture.whenStable();
      form.dispatchEvent(new Event('submit', { cancelable: true }));
      await fixture.whenStable();
      expect(
        [...el.querySelectorAll<HTMLButtonElement>('button[type=submit]')].every((b) => b.disabled),
      ).toBe(true);
      const req = http.expectOne('/api/classification-runs');
      const body = req.request.body as FormData;
      expect(body.get('file')).toBe(file);
      expect(body.get('name')).toBe(' Draft ledger ');
      expect(body.get('threshold')).toBe('0');
      expect(body.get('currency')).toBe('EUR');
      expect(body.get('use_llm')).toBe('true');
      if (success) {
        req.flush({ id: 31 });
        expect(navigate).toHaveBeenCalledWith(['/review', '31']);
      } else {
        req.flush(
          { detail: 'Reference ledger failure' },
          { status: 400, statusText: 'Bad Request' },
        );
        await fixture.whenStable();
        expect(el.textContent).toContain('Upload failed.');
        expect(el.textContent).toContain('Reference ledger failure');
        expect(text[0].value).toBe(' Draft ledger ');
        expect(navigate).not.toHaveBeenCalled();
      }
      await fixture.whenStable();
      expect(form.querySelector<HTMLButtonElement>('button[type=submit]')?.disabled).toBe(false);
    });
  }
  it('keeps missing-file submit a no-op and server LLM availability gating', async () => {
    const fixture = TestBed.createComponent(UploadPage);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush({ llm_enabled: false });
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const form = el.querySelectorAll('form')[1];
    expect(form.querySelector<HTMLInputElement>('[type=checkbox]')?.disabled).toBe(true);
    expect(form.textContent).toContain('(not enabled on this server)');
    form.dispatchEvent(new Event('submit', { cancelable: true }));
    http.expectNone((r) => r.method === 'POST');
  });
});
