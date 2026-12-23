import { Injectable } from '@angular/core';
/** Original filename/click/object-URL lifetime effects, separate from request orchestration. */
@Injectable({ providedIn: 'root' })
export class TaggingDownload {
  save(blob: Blob, bundle: boolean): void {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'openscope-esrs.' + (bundle ? 'zip' : 'xbrl');
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
