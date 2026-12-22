import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from '../../../core/api/params';
import type { FactorPage, FactorQuery } from './factor.models';

@Injectable({ providedIn: 'root' })
export class FactorsApi {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';
  factors(q: FactorQuery): Observable<FactorPage> {
    return this.http.get<FactorPage>(`${this.base}/factors`, { params: params(q) });
  }
}
