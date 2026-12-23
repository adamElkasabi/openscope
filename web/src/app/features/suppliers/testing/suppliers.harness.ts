import { vi, expect } from 'vitest';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { WritableSignal } from '@angular/core';
import { SuppliersState } from '../state/suppliers.state';
import { SuppliersPage } from '../pages/suppliers';
import { SupplierPortalState } from '../state/supplier-portal.state';
import { SupplierPortalPage } from '../pages/supplier-portal';
import type { SupplierRequest, Evidence, History, Preview } from './suppliers.reference-models';
import type { Portal, Submission } from './supplier-portal.reference-models';
import { REQUEST, PORTAL } from './suppliers.fixtures';
export interface WorkspaceHarness {
  requests: WritableSignal<SupplierRequest[]>;
  link: WritableSignal<string>;
  error: WritableSignal<string>;
  notice: WritableSignal<string>;
  busy: WritableSignal<boolean>;
  selected: WritableSignal<SupplierRequest | null>;
  files: WritableSignal<Evidence[]>;
  history: WritableSignal<History[]>;
  allocationRequest: WritableSignal<SupplierRequest | null>;
  preview: WritableSignal<Preview | null>;
  inventories: WritableSignal<{ id: number; name: string; reporting_year: number }[]>;
  notes: Record<number, string>;
  allocationText: string;
  previewInput: string;
  reverseText: string;
  model: {
    supplier: string;
    email: string;
    reporting_year: number;
    expires_in_days: number;
    delivery: string;
  };
  refresh(): void;
  invite(): void;
  review(r: SupplierRequest, decision: string): void;
  revoke(id: number): void;
  redeliver(id: number): void;
  inspect(r: SupplierRequest): void;
  download(id: number, f: Evidence): void;
  allocate(r: SupplierRequest): void;
  previewAllocation(): void;
  applyAllocation(): void;
  prepareReverse(e: History): void;
  reverse(): void;
}
export interface PortalHarness {
  portal: WritableSignal<Portal | null>;
  error: WritableSignal<string>;
  notice: WritableSignal<string>;
  busy: WritableSignal<boolean>;
  evidenceUrl: string;
  model: Submission;
  editable(): boolean;
  refresh(): void;
  attach(id: string, checked: boolean): void;
  upload(e: Event): void;
  withdraw(f: Evidence): void;
  download(f: Evidence): void;
  submit(): void;
}
export function configure(render = false): void {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  if (!render) {
    TestBed.overrideComponent(SuppliersPage, { set: { template: '' } });
    TestBed.overrideComponent(SupplierPortalPage, { set: { template: '' } });
  }
}
export async function workspace(list: SupplierRequest[] = [REQUEST]) {
  const fixture = TestBed.createComponent(SuppliersPage),
    state = fixture.debugElement.injector.get(SuppliersState) as unknown as WorkspaceHarness,
    http = TestBed.inject(HttpTestingController);
  const initial = http.expectOne('/api/supplier-requests');
  expect(initial.request.method).toBe('GET');
  initial.flush(list);
  await fixture.whenStable();
  return { fixture, state, http, el: fixture.nativeElement as HTMLElement };
}
export async function portal(data: Portal = PORTAL, hash = '#token=reference%2Bcapability') {
  history.replaceState({ reference: true }, '', '/supplier-portal?keep=1' + hash);
  const scrub = vi.spyOn(history, 'replaceState');
  const fixture = TestBed.createComponent(SupplierPortalPage),
    state = fixture.debugElement.injector.get(SupplierPortalState) as unknown as PortalHarness,
    http = TestBed.inject(HttpTestingController);
  if (new URLSearchParams(hash.slice(1)).get('token'))
    http.expectOne('/api/supplier-portal/request').flush(data);
  await fixture.whenStable();
  return { fixture, state, http, scrub, el: fixture.nativeElement as HTMLElement };
}
export function verify(): void {
  TestBed.inject(HttpTestingController).verify();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  history.replaceState(null, '', '/');
}
export function uploadEvent(files: File[] = []) {
  const input = document.createElement('input');
  input.type = 'file';
  Object.defineProperty(input, 'files', { value: files });
  const event = new Event('change');
  Object.defineProperty(event, 'target', { value: input });
  return { input, event };
}
export function downloadSpies() {
  const create = vi.fn<(blob: Blob) => string>(() => 'blob:reference-supplier'),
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
export function expectDownload(s: ReturnType<typeof downloadSpies>, blob: Blob, filename: string) {
  expect(s.create).toHaveBeenCalledWith(blob);
  expect(s.click).toHaveBeenCalledOnce();
  const link = s.make.mock.results.find(
    (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
  )?.value as HTMLAnchorElement;
  expect(link.download).toBe(filename);
  expect(link.href).toBe('blob:reference-supplier');
  expect(s.revoke).not.toHaveBeenCalled();
  const call = s.timer.mock.calls.find((c) => c[1] === 1000);
  expect(call).toBeDefined();
  if (typeof call?.[0] === 'function') call[0]();
  expect(s.revoke).toHaveBeenCalledWith('blob:reference-supplier');
}
