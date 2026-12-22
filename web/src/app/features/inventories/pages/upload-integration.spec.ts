import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { UploadPage } from '../../classification/pages/upload';

/** The mixed upload route remains composition, preserving shared busy/error UX for both forms. */
describe('inventory upload route integration', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  for (const success of [true, false]) {
    it(`keeps multipart upload, both-form busy state and ${success ? 'navigation' : 'visible failure'}`, async () => {
      TestBed.configureTestingModule({
        providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
      });
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
      const fixture = TestBed.createComponent(UploadPage);
      const http = TestBed.inject(HttpTestingController);
      http.expectOne('/api/meta').flush({ llm_enabled: false });
      await fixture.whenStable();
      const el = fixture.nativeElement as HTMLElement;
      const file = new File(['activity_id,quantity\nA1,2'], 'activities.csv');
      const picker = el.querySelector<HTMLInputElement>('input[aria-label="Activities CSV"]')!;
      Object.defineProperty(picker, 'files', { value: [file] });
      picker.dispatchEvent(new Event('change'));
      await fixture.whenStable();
      el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
      await fixture.whenStable();
      expect(
        [...el.querySelectorAll('button[type=submit]')].every(
          (b) => (b as HTMLButtonElement).disabled,
        ),
      ).toBe(true);
      const request = http.expectOne('/api/inventories');
      expect(request.request.method).toBe('POST');
      const body = request.request.body as FormData;
      expect(body.get('file')).toBe(file);
      expect(body.get('name')).toBe('My inventory');
      expect(body.get('gwp_set')).toBe('AR6');
      expect(body.get('derive_cat3')).toBe('true');
      if (success) {
        request.flush({ id: 42 });
        expect(navigate).toHaveBeenCalledWith(['/overview', '42']);
      } else {
        request.flush(
          { detail: 'Reference invalid CSV' },
          { status: 400, statusText: 'Bad Request' },
        );
        await fixture.whenStable();
        expect(el.textContent).toContain('Upload failed.');
        expect(el.textContent).toContain('Reference invalid CSV');
        expect(navigate).not.toHaveBeenCalled();
        expect(el.querySelector('button[type=submit]')?.hasAttribute('disabled')).toBe(false);
      }
    });
  }
});
