import { Injectable } from '@angular/core';
/** Concrete browser effects shared only by the two supplier routes. */
@Injectable({ providedIn: 'root' })
export class SupplierBrowser {
  absoluteLink(path: string): string {
    return location.origin + path;
  }
  uploadSelection(event: Event): { file: File; reset: () => void } | null {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return null;
    return {
      file,
      reset: () => {
        input.value = '';
      },
    };
  }
  download(blob: Blob, filename: string): void {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
