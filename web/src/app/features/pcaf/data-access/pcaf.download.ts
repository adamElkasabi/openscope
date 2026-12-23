import { Injectable } from '@angular/core';
import type { Portfolio, Result } from './pcaf.models';
/** Existing JSON/DOM/object-URL effects; no state ownership or new lifetime policy. */
@Injectable({ providedIn: 'root' })
export class PcafDownload {
  save(data: Portfolio, result: Result): void {
    const blob = new Blob([JSON.stringify({ data: data, result: result }, null, 2)], {
      type: 'application/json',
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'pcaf-input-result.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
