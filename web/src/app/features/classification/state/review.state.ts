import { Injectable, inject, signal } from '@angular/core';
import type { Subscription } from 'rxjs';
import { RuntimeApi } from '../../../core/api/runtime.api';
import { errorMessage } from '../../../core/api/errors';
import { FactorsApi } from '../../factors/data-access/factor.api';
import { ClassificationApi } from '../data-access/classification.api';
import { ReviewerStorage } from '../data-access/reviewer.storage';
import type {
  Run,
  RunLine,
  ReviewIn,
  Audit,
  Meta,
  Factor,
} from '../data-access/classification.models';

/** Per-route orchestration; returned line subscriptions retain route-effect cancellation. */
@Injectable()
export class ReviewState {
  private readonly runtimeApi = inject(RuntimeApi);
  private readonly api = inject(ClassificationApi);
  private readonly factorsApi = inject(FactorsApi);
  private readonly reviewerStorage = inject(ReviewerStorage);
  readonly runs = signal<Run[]>([]);
  readonly run = signal<Run | null>(null);
  readonly lines = signal<RunLine[]>([]);
  readonly audit = signal<Audit[]>([]);
  readonly meta = signal<Meta | null>(null);
  readonly spendFactors = signal<Factor[]>([]);
  readonly status = signal<string>('needs_review');
  readonly loaded = signal(false);
  readonly busy = signal(false);
  readonly error = signal('');
  readonly reviewer = signal(this.reviewerStorage.read());

  readonly editing = signal<string | null>(null);
  readonly ovCategory = signal('');
  readonly ovFactor = signal('');
  readonly ovNote = signal('');

  constructor() {
    this.runtimeApi.meta().subscribe((m) => this.meta.set(m));
    this.factorsApi
      .factors({ spend_only: true, limit: 2000 })
      .subscribe((p) => this.spendFactors.set(p.items));
  }

  setReviewer(v: string): void {
    this.reviewer.set(v);
    this.reviewerStorage.write(v);
  }

  startOverride(l: RunLine): void {
    this.ovCategory.set(l.scope3_category ? String(l.scope3_category) : '');
    this.ovFactor.set(l.factor_id ?? '');
    this.ovNote.set('');
    this.editing.set(l.line_id);
  }

  submitOverride(r: Run, l: RunLine): void {
    this.act(r, l, {
      action: 'override',
      scope3_category: Number(this.ovCategory()),
      factor_id: this.ovFactor(),
      note: this.ovNote(),
    });
  }

  act(
    r: Run,
    l: RunLine,
    body: Pick<ReviewIn, 'action'> & Partial<Omit<ReviewIn, 'reviewer' | 'action'>>,
  ): void {
    const reviewer = this.reviewer().trim();
    if (!reviewer) {
      this.error.set(
        'Enter your name as reviewer first: every decision is recorded in the audit log.',
      );
      return;
    }
    this.error.set('');
    this.api.review(r.id, l.line_id, { ...body, reviewer, note: body.note ?? '' }).subscribe({
      next: () => {
        this.editing.set(null);
        this.refresh(r.id);
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  exportRun(r: Run, onExport: (inventoryId: number) => void): void {
    this.busy.set(true);
    this.api.exportRun(r.id, `${r.name} (spend-based)`).subscribe({
      next: (res) => {
        this.busy.set(false);
        onExport(res.inventory_id);
      },
      error: (e: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(e));
      },
    });
  }

  loadDemo(onDemo: (runId: number) => void): void {
    this.runtimeApi.demo().subscribe({
      next: (d) => onDemo(d.run_id),
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  public loadRuns(id: string | undefined): void {
    this.api.runs().subscribe({
      next: (list) => {
        this.runs.set(list);
        this.loaded.set(true);
        const target = list.find((x) => String(x.id) === id) ?? list[0];
        if (target) this.refresh(target.id);
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  private refresh(id: number): void {
    this.api.run(id).subscribe((r) => this.run.set(r));
    this.api.audit(id).subscribe((a) => this.audit.set(a));
  }

  public loadLines(id: number, status: string): Subscription {
    return this.api.runLines(id, status).subscribe({
      next: (ls) => this.lines.set(ls),
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }
}
