import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Meta, DemoOut } from './runtime.models';

@Injectable({ providedIn: 'root' })
export class RuntimeApi {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';
  meta(): Observable<Meta> {
    return this.http.get<Meta>(`${this.base}/meta`);
  }

  demo(): Observable<DemoOut> {
    return this.http.post<DemoOut>(`${this.base}/demo`, {});
  }
}
