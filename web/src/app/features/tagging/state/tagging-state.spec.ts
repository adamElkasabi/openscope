import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TaggingState } from './tagging.state';
import { INVENTORIES, CATALOG, REPORT, VALIDATION } from '../testing/tagging.fixtures';
describe('Native tagging state without route/presentation', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns startup, parameters, coverage sequencing and validation fingerprint behavior', () => {
    TestBed.configureTestingModule({
      providers: [TaggingState, provideHttpClient(), provideHttpClientTesting()],
    });
    const state = TestBed.inject(TaggingState),
      http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/inventories').flush(INVENTORIES);
    http.expectOne('/api/xbrl/taxonomies').flush(CATALOG);
    state.inventoryId = 7;
    state.identifier = 'native';
    state.etsPercent = 0;
    state.refresh();
    http.expectOne((r) => r.url === '/api/inventories/7/disclosure/tagging').flush(REPORT);
    state.validate();
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation')
      .flush(VALIDATION);
    expect(state.params()['ets_share']).toBe('0');
    expect(state.canDownload()).toBe(true);
    state.scheme += ' changed';
    expect(state.canDownload()).toBe(false);
  });
});
