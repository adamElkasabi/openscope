import { Injectable, computed, inject, signal } from '@angular/core';
import { RuntimeApi } from '../../../core/api/runtime.api';
import { errorMessage } from '../../../core/api/errors';
import { InventoryApi } from '../../inventories/data-access/inventory.api';
import { PlanningApi } from '../data-access/planning.api';
import { ScenarioStorage } from '../data-access/scenario.storage';
import { TargetsDownload } from '../data-access/targets.download';
import { blankScenario, newLever } from './scenario.defaults';
import type {
  InventoryDetail,
  InventorySummary,
  Scenario,
  PathwayOut,
  Lever,
  TargetsFormat,
} from '../data-access/planning.models';
/** Per-route state. Existing uncancelled load/demo/simulation behavior is preserved. */
@Injectable()
export class PlanningState {
  private readonly runtimeApi = inject(RuntimeApi);
  private readonly inventoryApi = inject(InventoryApi);
  private readonly api = inject(PlanningApi);
  private readonly storage = inject(ScenarioStorage);
  private readonly downloads = inject(TargetsDownload);
  readonly inventories = signal<InventorySummary[]>([]);
  readonly inventory = signal<InventoryDetail | null>(null);
  readonly inventoryId = computed(() => this.inventory()?.id ?? null);
  readonly scenario = signal<Scenario | null>(null);
  readonly result = signal<PathwayOut | null>(null);
  readonly loaded = signal(false);
  readonly busy = signal(false);
  readonly error = signal('');
  readonly demoAvailable = signal(false);
  readonly initiallyOpen = signal<string | null>(null);
  constructor() {
    this.runtimeApi.meta().subscribe((m) => this.demoAvailable.set(m.demo_available));
  }
  private save(sc: Scenario): void {
    this.storage.write(this.inventoryId(), sc);
  }

  load(id: string | undefined): void {
    this.inventoryApi.inventories().subscribe({
      next: (list) => {
        this.inventories.set(list);
        this.loaded.set(true);
        const target = id ? Number(id) : list[0]?.id;
        if (target) {
          this.inventoryApi.inventory(target).subscribe((inv) => {
            this.inventory.set(inv);
            this.result.set(null);
            this.scenario.set(
              this.storage.read(inv.id) ??
                blankScenario(inv.reporting_year ?? new Date().getFullYear() - 1),
            );
          });
        }
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  private update(fn: (s: Scenario) => Scenario): void {
    const s = this.scenario();
    if (!s) return;
    const next = fn(s);
    this.scenario.set(next);
    this.save(next);
  }

  set<K extends keyof Scenario>(key: K, value: Scenario[K]): void {
    this.update((s) => ({ ...s, [key]: value }));
  }

  setGrowth(scope: string, v: number): void {
    this.update((s) => ({ ...s, bau_growth: { ...(s.bau_growth ?? {}), [scope]: v } }));
  }

  setLever(i: number, patch: Partial<Lever>): void {
    this.update((s) => ({
      ...s,
      levers: (s.levers ?? []).map((l, j) => (j === i ? { ...l, ...patch } : l)),
    }));
  }

  setSelector(i: number, patch: Partial<Lever['selector']>): void {
    this.update((s) => ({
      ...s,
      levers: (s.levers ?? []).map((l, j) =>
        j === i ? { ...l, selector: { ...l.selector, ...patch } } : l,
      ),
    }));
  }

  addLever(): void {
    this.update((s) => {
      const levers = s.levers ?? [];
      const lever = newLever(s.base_year, levers.length + 1);
      this.initiallyOpen.set(lever.id);
      return { ...s, levers: [...levers, lever] };
    });
  }

  removeLever(i: number): void {
    this.update((s) => ({ ...s, levers: (s.levers ?? []).filter((_, j) => j !== i) }));
  }

  loadDemoScenario(): void {
    this.api.demoScenario().subscribe({
      next: (sc) => {
        this.initiallyOpen.set(sc.levers?.[0]?.id ?? null);
        this.scenario.set(sc);
        this.save(sc);
        this.runPathway();
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  downloadTargets(format: TargetsFormat): void {
    const id = this.inventoryId();
    const sc = this.scenario();
    if (id === null || !sc) return;
    this.api.targetsFile(id, sc, format).subscribe({
      next: (blob) => {
        this.downloads.save(blob, sc, format);
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  runPathway(): void {
    const id = this.inventoryId();
    const sc = this.scenario();
    if (id === null || !sc) return;
    this.busy.set(true);
    this.error.set('');
    this.api.pathway(id, sc).subscribe({
      next: (r) => {
        this.result.set(r);
        this.busy.set(false);
      },
      error: (e: unknown) => {
        this.busy.set(false);
        this.error.set(errorMessage(e));
      },
    });
  }
}
