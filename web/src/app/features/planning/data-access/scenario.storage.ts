import { Injectable } from '@angular/core';
import type { Scenario } from './planning.models';
const STORAGE = 'openscope.scenario.';
/** Browser persistence only; deliberately retains existing parse/fallback behavior. */
@Injectable({ providedIn: 'root' })
export class ScenarioStorage {
  read(id: number): Scenario | null {
    try {
      const raw = localStorage.getItem(STORAGE + id);
      return raw ? (JSON.parse(raw) as Scenario) : null;
    } catch {
      return null;
    }
  }
  write(id: number | null, sc: Scenario): void {
    if (id === null) return;
    try {
      localStorage.setItem(STORAGE + id, JSON.stringify(sc));
    } catch {
      /* storage unavailable: the scenario lives for this session only */
    }
  }
}
