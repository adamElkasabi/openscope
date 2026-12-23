import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { EmptyState, Notice } from '../../../shared/ui/ui';
import { eventValue } from '../../../shared/ui/form-events';
import type {
  DisclosureOut,
  InventorySummary,
  Framework,
  GridKey,
  DisclosureFormat,
  DisclosureExports,
} from '../data-access/disclosure.models';
const n1 = new Intl.NumberFormat('en-GB', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

@Component({
  selector: 'os-disclosure-view',
  imports: [RouterLink, Notice, EmptyState],
  templateUrl: './disclosure-view.html',
})
export class DisclosureView {
  readonly inventories = input.required<InventorySummary[]>();
  readonly inventoryId = input.required<number | null>();
  readonly loaded = input.required<boolean>();
  readonly selectingInventory = input.required<boolean>();
  readonly error = input.required<string>();
  readonly d = input.required<DisclosureOut | null>();
  readonly framework = input.required<Framework>();
  readonly priorId = input.required<number | null>();
  readonly baseId = input.required<number | null>();
  readonly netRevenue = input.required<number | null>();
  readonly currency = input.required<string>();
  readonly etsShare = input.required<number | null>();
  readonly grid = input.required<Record<GridKey, number | null>>();
  readonly exportUrls = input.required<DisclosureExports>();
  readonly inventorySelected = output<Event>();
  readonly frameworkChanged = output<Framework>();
  readonly priorChanged = output<number | null>();
  readonly baseChanged = output<number | null>();
  readonly revenueChanged = output<number | null>();
  readonly currencyChanged = output<string>();
  readonly etsChanged = output<number | null>();
  readonly gridChanged = output<{ key: GridKey; value: number | null }>();
  protected readonly eventValue = eventValue;
  protected selectInventory(ev: Event): void {
    this.inventorySelected.emit(ev);
  }
  protected setGrid(key: GridKey, value: number | null): void {
    this.gridChanged.emit({ key, value });
  }
  protected exportUrl(format: DisclosureFormat): string {
    return this.exportUrls()[format];
  }
  protected readonly frameworks: { value: Framework; label: string }[] = [
    { value: 'esrs', label: 'ESRS E1' },
    { value: 'issb', label: 'IFRS S2' },
  ];
  protected readonly formats: { value: 'csv' | 'md' | 'json'; label: string }[] = [
    { value: 'csv', label: 'CSV' },
    { value: 'md', label: 'Markdown' },
    { value: 'json', label: 'JSON' },
  ];
  protected readonly gridFields: { key: GridKey; label: string; placeholder: string }[] = [
    { key: 'grid_fossil', label: 'Fossil', placeholder: 'e.g. 40' },
    { key: 'grid_nuclear', label: 'Nuclear', placeholder: 'e.g. 15' },
    { key: 'grid_renewable', label: 'Renewable', placeholder: 'e.g. 45' },
  ];
  protected readonly others = computed(() =>
    this.inventories().filter((i) => i.id !== this.inventoryId()),
  );
  protected readonly blockers = computed(
    () => this.d()?.checks.filter((c) => c.level === 'blocker').length ?? 0,
  );
  protected toId(ev: Event): number | null {
    const v = (ev.target as HTMLSelectElement).value;
    return v ? Number(v) : null;
  }
  protected toNum(ev: Event): number | null {
    const v = (ev.target as HTMLInputElement).value;
    return v === '' ? null : Number(v);
  }
  protected num(v: number | null | undefined): string {
    return v === null || v === undefined ? '' : n1.format(v);
  }
  protected change(v: number | null | undefined): string {
    if (v === null || v === undefined) return '';
    return `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)}%`;
  }
  protected isTotal(key: string): boolean {
    return key.startsWith('total_') || key === 'energy_total';
  }
  protected sectionTitle(section: string): string {
    return (
      {
        'E1-6': 'E1-6 · Gross Scopes 1, 2, 3 and total GHG emissions',
        'E1-5': 'E1-5 · Energy consumption and mix',
        S2: 'IFRS S2 §29(a) · Greenhouse gas emissions',
      }[section] ?? section
    );
  }
  protected icon(level: string): string {
    return { blocker: '✕', warning: '⚠', info: 'ⓘ' }[level] ?? '•';
  }
  protected tone(level: string): string {
    return { blocker: 'text-crit', warning: 'text-warn', info: 'text-muted' }[level] ?? '';
  }
  protected levelLabel(level: string): string {
    return { blocker: 'Blocker', warning: 'Warning', info: 'Note' }[level] ?? level;
  }
}
