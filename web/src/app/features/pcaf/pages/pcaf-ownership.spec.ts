import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { PcafPage } from './pcaf';
import { PcafState } from '../state/pcaf.state';
import { COVERAGE, TEMPLATES, RESULT } from '../testing/pcaf.fixtures';
describe('Native PCAF route ownership and preserved lifetime policy', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      imports: [PcafPage],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('isolates mutable state per route instance and does not promote it to root scope', () => {
    expect(() => TestBed.inject(PcafState)).toThrow();
    const a = TestBed.createComponent(PcafPage),
      b = TestBed.createComponent(PcafPage);
    const sa = a.debugElement.injector.get(PcafState),
      sb = b.debugElement.injector.get(PcafState);
    expect(sa).not.toBe(sb);
    const http = TestBed.inject(HttpTestingController);
    for (const r of http.match(() => true))
      r.flush(
        r.request.url.endsWith('methodology')
          ? COVERAGE
          : r.request.url.endsWith('templates')
            ? TEMPLATES
            : [],
      );
    sa.input = 'draft';
    expect(sb.input).not.toBe('draft');
    a.destroy();
    b.destroy();
  });
  it('does not introduce destroy cancellation for the original outstanding subscription', () => {
    const f = TestBed.createComponent(PcafPage),
      state = f.debugElement.injector.get(PcafState),
      http = TestBed.inject(HttpTestingController);
    for (const r of http.match(() => true))
      r.flush(
        r.request.url.endsWith('methodology')
          ? COVERAGE
          : r.request.url.endsWith('templates')
            ? TEMPLATES
            : [],
      );
    state.calculate(false);
    const req = http.expectOne('/api/pcaf/calculate');
    f.destroy();
    expect(req.cancelled).toBe(false);
    req.flush(RESULT);
    expect(state.result()).toEqual(RESULT);
    expect(state.busy()).toBe(false);
  });
});
