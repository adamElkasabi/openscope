import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PcafState } from './pcaf.state';
import { COVERAGE, TEMPLATES, RESULT, SAVED } from '../testing/pcaf.fixtures';
describe('Native PCAF state without a route or view', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [PcafState, provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns initialization, local template reset, calculate and immutable save refresh', () => {
    const state = TestBed.inject(PcafState),
      http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/pcaf/methodology').flush(COVERAGE);
    http.expectOne('/api/pcaf/templates').flush(TEMPLATES);
    http.expectOne('/api/pcaf/portfolios').flush([]);
    state.calculate(false);
    http.expectOne('/api/pcaf/calculate').flush(RESULT);
    expect(state.result()).toEqual(RESULT);
    expect(state.saved()).toEqual([]);
    state.calculate(true);
    http.expectOne('/api/pcaf/portfolios').flush(SAVED);
    http.expectOne('/api/pcaf/portfolios').flush([SAVED]);
    expect(state.saved()).toEqual([SAVED]);
    state.useTemplate();
    expect(state.result()).toBeNull();
  });
});
