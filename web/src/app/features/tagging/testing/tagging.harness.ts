import { vi } from 'vitest';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { WritableSignal } from '@angular/core';
import type { InventorySummary } from '../data-access/tagging.models';
import { TaggingPage } from '../pages/tagging';
import { TaggingState } from '../state/tagging.state';
import type { Catalog, Tagging, Validation } from './tagging.reference-models';
import { INVENTORIES, CATALOG, VALIDATION } from './tagging.fixtures';
export interface Harness {
  inventories: WritableSignal<InventorySummary[]>;
  catalog: WritableSignal<Catalog | null>;
  report: WritableSignal<Tagging | null>;
  validation: WritableSignal<Validation | null>;
  error: WritableSignal<string>;
  busy: WritableSignal<boolean>;
  inventoryId: number | null;
  priorId: number | null;
  baseId: number | null;
  taxonomyId: string;
  identifier: string;
  scheme: string;
  netRevenue: number | null;
  currency: string;
  etsPercent: number | null;
  params(): Record<string, string>;
  isCurrent(): boolean;
  canDownload(): boolean | undefined;
  refresh(): void;
  validate(): void;
  download(bundle: boolean): void;
}
export function configure(render = false): void {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  if (!render) TestBed.overrideComponent(TaggingPage, { set: { template: '' } });
}
export async function boot(options: { inventoryError?: boolean; catalogError?: boolean } = {}) {
  const fixture = TestBed.createComponent(TaggingPage),
    state = fixture.debugElement.injector.get(TaggingState) as unknown as Harness,
    http = TestBed.inject(HttpTestingController),
    initial = http.match(() => true);
  for (const req of initial) {
    const inventories = req.request.url === '/api/inventories';
    if (inventories ? options.inventoryError : options.catalogError)
      req.flush(
        { detail: inventories ? 'Reference inventory failure' : 'Reference catalog failure' },
        { status: 500, statusText: 'Failed' },
      );
    else req.flush(inventories ? INVENTORIES : CATALOG);
  }
  await fixture.whenStable();
  return { fixture, state, http, initial, el: fixture.nativeElement as HTMLElement };
}
export function validated(state: Harness, http: HttpTestingController) {
  state.inventoryId = 7;
  state.validate();
  http
    .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation')
    .flush(VALIDATION);
}
export function verify(): void {
  TestBed.inject(HttpTestingController).verify();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
}
export function blobError(text: string | Promise<string>): Blob {
  const blob = new Blob(['reference error'], { type: 'application/json' });
  Object.defineProperty(blob, 'text', { value: () => Promise.resolve(text) });
  return blob;
}
export function downloadSpies() {
  const create = vi.fn<(blob: Blob) => string>(() => 'blob:reference-tagging'),
    revoke = vi.fn<(url: string) => void>();
  vi.stubGlobal(
    'URL',
    Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }),
  );
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {}),
    make = vi.spyOn(document, 'createElement'),
    timer = vi.spyOn(globalThis, 'setTimeout');
  return { create, revoke, click, make, timer };
}
