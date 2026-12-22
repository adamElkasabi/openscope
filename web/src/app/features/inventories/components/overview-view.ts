import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { NgxEchartsDirective, provideEchartsCore } from 'ngx-echarts';
import * as echarts from 'echarts/core';
import { BarChart } from 'echarts/charts';
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import type { InventoryDetail, InventorySummary } from '../data-access/inventory.models';
import { orderedColumns, rankedBars, scopeComposition } from '../../../shared/charts/options';
import type { ChartTokens } from '../../../shared/charts/tokens';
import { METHOD_LABELS, percent, tco2e } from '../../../shared/format/format';
import { ChartCard, EmptyState, HowItWorks, Notice, StatTile } from '../../../shared/ui/ui';
echarts.use([BarChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

/** Pure inventory presentation: receives data and tokens; emits navigation/demo intent. */
@Component({
  selector: 'os-inventory-overview',
  imports: [RouterLink, NgxEchartsDirective, StatTile, Notice, ChartCard, EmptyState, HowItWorks],
  providers: [provideEchartsCore({ echarts })],
  templateUrl: './overview-view.html',
})
export class InventoryOverviewView {
  readonly inv = input<InventoryDetail | null>(null);
  readonly inventories = input<InventorySummary[]>([]);
  readonly loaded = input(false);
  readonly busy = input(false);
  readonly error = input('');
  readonly tokens = input.required<ChartTokens>();
  readonly selected = output<string>();
  readonly demoRequested = output<void>();
  protected readonly t = computed(() => this.inv()!.analytics.totals);
  protected readonly scopeParts = computed(() => [
    { label: 'Scope 1', value: this.t().scope1_tco2e },
    { label: 'Scope 2 (market)', value: this.t().scope2_market_tco2e },
    { label: 'Scope 3', value: this.t().scope3_tco2e },
  ]);
  protected readonly scopeChart = computed(() =>
    scopeComposition(this.scopeParts(), this.tokens()),
  );
  protected readonly categoryChart = computed(() =>
    rankedBars(
      this.t().scope3_by_category.map((c) => ({
        label: `${c.category}. ${c.label}`,
        value: c.tco2e,
      })),
      this.tokens(),
      { color: this.tokens().scope[2] },
    ),
  );
  protected readonly categoryHeight = computed(() => 24 + 34 * this.t().scope3_by_category.length);
  protected readonly qualityChart = computed(() => {
    const byScore = new Map(this.inv()!.analytics.data_quality.map((q) => [q.score, q.tco2e]));
    return orderedColumns(
      [1, 2, 3, 4, 5].map((s) => ({ label: String(s), value: byScore.get(s) ?? 0 })),
      this.tokens(),
    );
  });

  protected readonly fmt = tco2e;
  protected readonly pct = percent;
  protected methodLabel(m: string): string {
    return METHOD_LABELS[m] ?? m;
  }

  protected select(event: Event): void {
    this.selected.emit((event.target as HTMLSelectElement).value);
  }
  protected loadDemo(): void {
    this.demoRequested.emit();
  }
}
