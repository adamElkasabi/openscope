import { HttpParams } from '@angular/common/http';

export function params(values: Record<string, string | number | boolean | null | undefined>) {
  let p = new HttpParams();
  for (const [k, v] of Object.entries(values)) {
    if (v !== null && v !== undefined && v !== '') p = p.set(k, String(v));
  }
  return p;
}
