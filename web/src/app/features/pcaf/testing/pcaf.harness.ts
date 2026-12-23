import { vi } from 'vitest';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { Signal } from '@angular/core';
import { PcafPage } from '../pages/pcaf';
import { PcafState } from '../state/pcaf.state';
import type { Portfolio, Result, Saved, Coverage } from './pcaf.reference-models';
import { COVERAGE, TEMPLATES, SAVED } from './pcaf.fixtures';
export interface Harness {
  error: Signal<string>;
  busy: Signal<boolean>;
  result: Signal<Result | null>;
  saved: Signal<Saved[]>;
  coverage: Signal<Coverage | null>;
  templateNames: Signal<string[]>;
  selectedTemplate: string;
  input: string;
  useTemplate(): void;
  load(p: Saved): void;
  refresh(): void;
  calculate(save: boolean): void;
  download(): void;
}
export function configure(render = false): void {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  if (!render) TestBed.overrideComponent(PcafPage, { set: { template: '' } });
}
export async function boot(
  options: {
    templates?: Record<string, Portfolio>;
    saved?: Saved[];
    templatesError?: boolean;
    listError?: boolean;
  } = {},
) {
  const fixture = TestBed.createComponent(PcafPage),
    state = fixture.debugElement.injector.get(PcafState) as unknown as Harness,
    http = TestBed.inject(HttpTestingController);
  const initial = http.match(() => true);
  const method = initial.find((r) => r.request.url === '/api/pcaf/methodology')!;
  const templates = initial.find((r) => r.request.url === '/api/pcaf/templates')!;
  const list = initial.find((r) => r.request.url === '/api/pcaf/portfolios')!;
  method.flush(COVERAGE);
  if (options.templatesError)
    templates.flush(
      { detail: 'Reference templates failure' },
      { status: 500, statusText: 'Failed' },
    );
  else templates.flush(options.templates ?? TEMPLATES);
  if (options.listError)
    list.flush({ detail: 'Reference saved failure' }, { status: 500, statusText: 'Failed' });
  else list.flush(options.saved ?? [SAVED]);
  await fixture.whenStable();
  return { fixture, state, http, initial, el: fixture.nativeElement as HTMLElement };
}
export function verify(): void {
  TestBed.inject(HttpTestingController).verify();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
}
export function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
}
