import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { NgxEchartsDirective, provideEchartsCore } from 'ngx-echarts';
import * as echarts from 'echarts/core';
import { CustomChart, LineChart } from 'echarts/charts';
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components';
import { CanvasRenderer } from 'echarts/renderers';
import { macc, trajectory } from '../../../shared/charts/options';
import type { ChartTokens } from '../../../shared/charts/tokens';
import { percent, tco2e } from '../../../shared/format/format';
import { eventValue } from '../../../shared/ui/form-events';
import { ChartCard, EmptyState, Notice, StatTile } from '../../../shared/ui/ui';
import { TargetsPanel } from './targets-panel';
import type {
  InventorySummary,
  Scenario,
  Lever,
  PathwayOut,
  TargetsFormat,
  ScenarioEdit,
} from '../data-access/planning.models';
echarts.use([
  LineChart,
  CustomChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);

const list = (v: string): number[] | null => {
  const xs = v
    .split(',')
    .map((x) => Number(x.trim()))
    .filter((x) => Number.isInteger(x) && x > 0);
  return xs.length ? xs : null;
};

@Component({
  selector: 'os-pathways-view',
  imports: [RouterLink, NgxEchartsDirective, ChartCard, EmptyState, Notice, StatTile, TargetsPanel],
  providers: [provideEchartsCore({ echarts })],
  templateUrl: './pathways-view.html',
})
export class PathwaysView {
  readonly inventories = input.required<InventorySummary[]>();
  readonly inventoryId = input.required<number | null>();
  readonly scenario = input.required<Scenario | null>();
  readonly result = input.required<PathwayOut | null>();
  readonly loaded = input.required<boolean>();
  readonly busy = input.required<boolean>();
  readonly error = input.required<string>();
  readonly demoAvailable = input.required<boolean>();
  readonly initiallyOpen = input.required<string | null>();
  readonly tokens = input.required<ChartTokens>();
  readonly inventorySelected = output<Event>();
  readonly demoRequested = output<void>();
  readonly simulationRequested = output<void>();
  readonly targetsRequested = output<TargetsFormat>();
  readonly scenarioEdited = output<ScenarioEdit>();
  readonly growthEdited = output<{ scope: string; value: number }>();
  readonly leverEdited = output<{ index: number; patch: Partial<Lever> }>();
  readonly selectorEdited = output<{ index: number; patch: Partial<Lever['selector']> }>();
  readonly leverAdded = output<void>();
  readonly leverRemoved = output<number>();
  protected readonly eventValue = eventValue;
  protected selectInventory(ev: Event): void {
    this.inventorySelected.emit(ev);
  }
  protected loadDemoScenario(): void {
    this.demoRequested.emit();
  }
  protected runPathway(): void {
    this.simulationRequested.emit();
  }
  protected downloadTargets(format: TargetsFormat): void {
    this.targetsRequested.emit(format);
  }
  protected set<K extends keyof Scenario>(key: K, value: Scenario[K]): void {
    this.scenarioEdited.emit({ key, value });
  }
  protected setGrowth(scope: string, value: number): void {
    this.growthEdited.emit({ scope, value });
  }
  protected setLever(index: number, patch: Partial<Lever>): void {
    this.leverEdited.emit({ index, patch });
  }
  protected setSelector(index: number, patch: Partial<Lever['selector']>): void {
    this.selectorEdited.emit({ index, patch });
  }
  protected addLever(): void {
    this.leverAdded.emit();
  }
  protected removeLever(index: number): void {
    this.leverRemoved.emit(index);
  }

  protected readonly illustrative = computed(() =>
    (this.scenario()?.levers ?? []).some((l) => /illustrative/i.test(l.assumptions ?? '')),
  );

  protected readonly trajectoryChart = computed(() => {
    const r = this.result();
    return r ? trajectory(r, this.tokens()) : {};
  });

  protected readonly maccChart = computed(() => {
    const r = this.result();
    if (!r) return {};
    const bars = r.levers
      .filter((l) => l.mac !== null && l.abatement_tco2e > 0)
      .map((l) => ({
        rank: l.merit_rank,
        name: l.name,
        abatement: l.abatement_tco2e,
        mac: l.mac!,
      }));
    return macc(bars, this.tokens(), r.currency);
  });

  protected readonly fmt = tco2e;

  protected readonly pct = percent;

  protected readonly list = list;

  protected whole(v: number): string {
    return Math.round(v).toLocaleString('en-GB');
  }

  protected pctIn(v: number | null | undefined): number {
    return Math.round((v ?? 0) * 1000) / 10;
  }

  protected pctOut(ev: Event): number {
    return Number((ev.target as HTMLInputElement).value) / 100;
  }

  protected change(r: PathwayOut): string {
    const last = r.pathway[r.pathway.length - 1];
    return `${last <= r.base_tco2e ? '−' : '+'}${percent(Math.abs(last / r.base_tco2e - 1))}`;
  }

  protected groups(r: PathwayOut) {
    return [
      { label: 'Scope 1+2', g: r.scope12 },
      { label: 'Scope 3', g: r.scope3 },
    ].map(({ label, g }) => ({
      label,
      ok: g.gap_tco2e <= 0,
      gap: g.gap_tco2e,
      pathway: g.pathway_tco2e,
      target: g.target_tco2e,
      prob: g.probability_meets_target,
    }));
  }
}
