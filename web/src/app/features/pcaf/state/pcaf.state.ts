import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { PcafApi } from '../data-access/pcaf.api';
import { PcafDownload } from '../data-access/pcaf.download';
import type { Portfolio, Result, Saved, Coverage } from '../data-access/pcaf.models';
@Injectable()
export class PcafState {
  private readonly api = inject(PcafApi);
  private readonly downloads = inject(PcafDownload);
  readonly error = signal('');
  readonly busy = signal(false);
  readonly result = signal<Result | null>(null);
  readonly saved = signal<Saved[]>([]);
  readonly coverage = signal<Coverage | null>(null);
  readonly templateNames = signal<string[]>([]);
  private templates: Record<string, Portfolio> = {};
  private calculatedInput: Portfolio | null = null;
  selectedTemplate = 'business_loans_unlisted_equity/reported';
  input = '';

  constructor() {
    this.api.methodology().subscribe({ next: (c) => this.coverage.set(c) });
    this.api.templates().subscribe({
      next: (templates) => {
        this.templates = templates;
        this.templateNames.set(Object.keys(templates));
        this.useTemplate();
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
    this.refresh();
  }
  useTemplate() {
    if (!this.templates[this.selectedTemplate]) return;
    this.input = JSON.stringify(this.templates[this.selectedTemplate], null, 2);
    this.error.set('');
    this.result.set(null);
    this.calculatedInput = null;
  }
  load(p: Saved) {
    this.input = JSON.stringify(p.data, null, 2);
    this.calculatedInput = structuredClone(p.data);
    this.result.set(p.result);
    this.error.set('');
  }
  refresh() {
    this.api.portfolios().subscribe({
      next: (p) => this.saved.set(p),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  calculate(save: boolean) {
    this.error.set('');
    let body: Portfolio;
    try {
      body = JSON.parse(this.input);
      if (body.schema_version !== 2)
        throw new Error(
          'Use an explicit schema_version 2 portfolio. Legacy snapshots are view-only here.',
        );
    } catch (e) {
      this.error.set(e instanceof Error ? e.message : 'Invalid portfolio JSON');
      return;
    }
    this.busy.set(true);
    // The displayed result remains tied to this exact submitted snapshot, not later editor changes.
    const snapshot = structuredClone(body);
    if (save)
      this.api.save(body).subscribe({
        next: (p) => {
          this.calculatedInput = snapshot;
          this.result.set(p.result);
          this.busy.set(false);
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.result.set(null);
          this.error.set(errorMessage(e));
        },
      });
    else
      this.api.calculate(body).subscribe({
        next: (r) => {
          this.calculatedInput = snapshot;
          this.result.set(r);
          this.busy.set(false);
        },
        error: (e) => {
          this.busy.set(false);
          this.result.set(null);
          this.error.set(errorMessage(e));
        },
      });
  }
  download() {
    const result = this.result();
    if (!result || !this.calculatedInput) return;
    this.downloads.save(this.calculatedInput, result);
  }
}
