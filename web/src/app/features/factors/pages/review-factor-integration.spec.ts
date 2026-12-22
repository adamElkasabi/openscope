import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ReviewPage } from '../../classification/pages/review';
import { REFERENCE_PAGE } from '../testing/factor.fixtures';

describe('existing review route factor consumer', () => {
  it('requests the same spend-only catalog through the actual native factor owner', async () => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(ReviewPage);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush({ llm_enabled: false, scope3_categories: [] });
    const factors = http.expectOne('/api/factors?spend_only=true&limit=2000');
    expect(factors.request.method).toBe('GET');
    factors.flush(REFERENCE_PAGE);
    fixture.detectChanges();
    http.expectOne('/api/classification-runs').flush([]);
    await fixture.whenStable();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain(
      'No classification runs yet',
    );
    http.verify();
  });
});
