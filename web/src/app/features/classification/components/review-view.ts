import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { EmptyState, Notice } from '../../../shared/ui/ui';
import { eventValue } from '../../../shared/ui/form-events';
import { money, percent } from '../../../shared/format/format';
import { STATUSES } from '../data-access/classification.models';
import type {
  Run,
  RunLine,
  Audit,
  Meta,
  Factor,
  ReviewSelection,
  ReviewActionRequest,
} from '../data-access/classification.models';

const STATUS_LABELS: Record<string, string> = {
  needs_review: 'Needs review',
  auto_accepted: 'Auto-accepted',
  reviewed: 'Reviewed',
  excluded: 'Excluded',
};

@Component({
  selector: 'os-classification-review',
  imports: [RouterLink, Notice, EmptyState],
  templateUrl: './review-view.html',
})
export class ReviewView {
  readonly runs = input<Run[]>([]);
  readonly run = input<Run | null>(null);
  readonly lines = input<RunLine[]>([]);
  readonly audit = input<Audit[]>([]);
  readonly meta = input<Meta | null>(null);
  readonly spendFactors = input<Factor[]>([]);
  readonly status = input<string>('needs_review');
  readonly loaded = input(false);
  readonly busy = input(false);
  readonly error = input('');
  readonly reviewer = input('');
  readonly editing = input<string | null>(null);
  readonly ovCategory = input('');
  readonly ovFactor = input('');
  readonly ovNote = input('');
  readonly demoRequested = output<void>();
  readonly runSelected = output<string>();
  readonly reviewerChanged = output<string>();
  readonly exportRequested = output<Run>();
  readonly statusChanged = output<string>();
  readonly overrideSubmitted = output<ReviewSelection>();
  readonly categoryChanged = output<string>();
  readonly factorChanged = output<string>();
  readonly noteChanged = output<string>();
  readonly editingChanged = output<string | null>();
  readonly overrideStarted = output<RunLine>();
  readonly acted = output<ReviewActionRequest>();
  protected readonly statuses = STATUSES;
  protected readonly String = String;
  protected readonly value = eventValue;
  protected readonly pct = percent;
  protected readonly cash = money;
  private readonly categories = computed(
    () => new Map((this.meta()?.scope3_categories ?? []).map((c) => [c.value, c.label])),
  );
  protected label(s: string): string {
    return STATUS_LABELS[s] ?? s;
  }

  protected categoryLabel(c: number): string {
    return this.categories().get(c) ?? '';
  }

  protected spendShare(r: Run, s: string): string {
    const total = Object.values(r.spend_by_status).reduce((a, b) => a + b, 0) || 1;
    return percent((r.spend_by_status[s] ?? 0) / total);
  }

  protected failedBatches(r: Run): number {
    const f = r.llm_usage['failed_batches'];
    return Array.isArray(f) ? f.length : 0;
  }

  protected canAccept(l: RunLine): boolean {
    if (l.source === 'reviewer') return false;
    return l.decision === 'exclude' || (l.decision === 'classify' && !!l.factor_id);
  }

  protected factorName(id: string): string {
    if (!id) return '';
    return this.spendFactors().find((f) => f.factor_id === id)?.name ?? 'Unknown factor id';
  }

  protected factorsFor(category: string): Factor[] {
    const c = Number(category);
    const all = this.spendFactors();
    const matching = all.filter((f) => f.scope3_category === c);
    return matching.length ? [...matching, ...all.filter((f) => f.scope3_category !== c)] : all;
  }

  protected describe(c: Record<string, unknown>): string {
    if (c['decision'] === 'exclude') return 'exclude';
    if (c['scope3_category']) return `cat ${c['scope3_category']} · ${c['factor_id'] ?? '—'}`;
    return String(c['decision'] ?? '');
  }
}
