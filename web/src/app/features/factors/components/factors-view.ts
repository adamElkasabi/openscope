import { Component, input, output } from '@angular/core';
import { FACTOR_PAGE_SIZE } from '../data-access/factor.models';
import type { Factor } from '../data-access/factor.models';
import { Notice } from '../../../shared/ui/ui';
import { eventValue } from '../../../shared/ui/form-events';

@Component({ selector: 'os-factors-view', imports: [Notice], templateUrl: './factors-view.html' })
export class FactorsView {
  readonly q = input('');
  readonly items = input<Factor[]>([]);
  readonly total = input(0);
  readonly offset = input(0);
  readonly error = input('');
  readonly queryChanged = output<string>();
  readonly scopeChanged = output<string>();
  readonly searched = output<number>();
  protected readonly PAGE = FACTOR_PAGE_SIZE;
  protected readonly value = eventValue;
  protected gases(f: Factor): [string, number][] {
    return Object.entries(f.gases);
  }
}
