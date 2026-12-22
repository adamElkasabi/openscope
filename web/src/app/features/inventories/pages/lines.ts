import { Component, effect, inject, input } from '@angular/core';
import { ThemeService } from '../../../core/theme/theme.service';
import { InventoryLinesView } from '../components/lines-view';
import { LinesState } from '../state/lines.state';

@Component({
  selector: 'os-lines',
  imports: [InventoryLinesView],
  providers: [LinesState],
  template: `<os-inventory-lines
    [id]="id()"
    [lines]="state.lines()"
    [error]="state.error()"
    [tokens]="tokens()"
  />`,
})
export class LinesPage {
  readonly id = input.required<string>();
  protected readonly state = inject(LinesState);
  protected readonly tokens = inject(ThemeService).tokens;
  constructor() {
    effect(() => this.state.load(Number(this.id())));
  }
}
