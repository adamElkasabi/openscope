import { Component, effect, inject, input } from '@angular/core';
import { Router } from '@angular/router';
import { ReviewView } from '../components/review-view';
import { ReviewState } from '../state/review.state';
import type { Run } from '../data-access/classification.models';

@Component({
  selector: 'os-review',
  imports: [ReviewView],
  providers: [ReviewState],
  template: `<os-classification-review
    [runs]="state.runs()"
    [run]="state.run()"
    [lines]="state.lines()"
    [audit]="state.audit()"
    [meta]="state.meta()"
    [spendFactors]="state.spendFactors()"
    [status]="state.status()"
    [loaded]="state.loaded()"
    [busy]="state.busy()"
    [error]="state.error()"
    [reviewer]="state.reviewer()"
    [editing]="state.editing()"
    [ovCategory]="state.ovCategory()"
    [ovFactor]="state.ovFactor()"
    [ovNote]="state.ovNote()"
    (demoRequested)="loadDemo()"
    (runSelected)="selectRun($event)"
    (reviewerChanged)="state.setReviewer($event)"
    (exportRequested)="exportRun($event)"
    (statusChanged)="state.status.set($event)"
    (overrideSubmitted)="state.submitOverride($event.run, $event.line)"
    (categoryChanged)="state.ovCategory.set($event)"
    (factorChanged)="state.ovFactor.set($event)"
    (noteChanged)="state.ovNote.set($event)"
    (editingChanged)="state.editing.set($event)"
    (overrideStarted)="state.startOverride($event)"
    (acted)="state.act($event.run, $event.line, $event.body)"
  />`,
})
export class ReviewPage {
  readonly runId = input<string>();
  protected readonly state = inject(ReviewState);
  private readonly router = inject(Router);
  constructor() {
    effect(() => this.state.loadRuns(this.runId()));
    effect((onCleanup) => {
      const r = this.state.run();
      const s = this.state.status();
      if (!r) return;
      const sub = this.state.loadLines(r.id, s);
      onCleanup(() => sub.unsubscribe());
    });
  }
  protected selectRun(id: string): void {
    this.router.navigate(['/review', id]);
  }
  protected exportRun(r: Run): void {
    this.state.exportRun(r, (id) => this.router.navigate(['/overview', id]));
  }
  protected loadDemo(): void {
    this.state.loadDemo((id) => this.router.navigate(['/review', id]));
  }
}
