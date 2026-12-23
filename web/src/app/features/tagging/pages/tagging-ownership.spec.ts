import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TaggingPage } from './tagging';
import { TaggingState } from '../state/tagging.state';
import { INVENTORIES, CATALOG, REPORT, VALIDATION } from '../testing/tagging.fixtures';
describe('Native tagging route ownership and preserved lifetime', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  function initial() {
    const http = TestBed.inject(HttpTestingController);
    http.match('/api/inventories').forEach((r) => r.flush(INVENTORIES));
    http.match('/api/xbrl/taxonomies').forEach((r) => r.flush(CATALOG));
    return http;
  }
  it('provides separate state per route instance, never a global mutable store', () => {
    expect(() => TestBed.inject(TaggingState)).toThrow();
    const a = TestBed.createComponent(TaggingPage),
      b = TestBed.createComponent(TaggingPage),
      sa = a.debugElement.injector.get(TaggingState),
      sb = b.debugElement.injector.get(TaggingState);
    initial();
    sa.identifier = 'private draft';
    sa.inventoryId = 7;
    expect(sa).not.toBe(sb);
    expect(sb.identifier).toBe('');
    expect(sb.inventoryId).toBeNull();
    a.destroy();
    b.destroy();
  });
  it('does not introduce destruction cancellation to original coverage or validation subscriptions', () => {
    const f = TestBed.createComponent(TaggingPage),
      state = f.debugElement.injector.get(TaggingState),
      http = initial();
    state.inventoryId = 7;
    state.refresh();
    state.validate();
    const coverage = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging'),
      validation = http.expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation');
    f.destroy();
    expect(coverage.cancelled).toBe(false);
    expect(validation.cancelled).toBe(false);
    coverage.flush(REPORT);
    validation.flush(VALIDATION);
    expect(state.report()).toEqual(REPORT);
    expect(state.canDownload()).toBe(true);
  });
});
