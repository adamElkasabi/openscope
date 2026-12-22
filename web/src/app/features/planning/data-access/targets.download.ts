import { Injectable } from '@angular/core';
import type { Scenario, TargetsFormat } from './planning.models';
/** Existing object-URL lifetime and filename effects, isolated from orchestration/UI. */
@Injectable({ providedIn: 'root' })
export class TargetsDownload {
  save(blob: Blob, sc: Scenario, format: TargetsFormat): void {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `openscope-esrs-e1-4-${sc.base_year}-${sc.target_year}.${format}`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }
}
