import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Portfolio, Result, Saved, Coverage } from './pcaf.models';
@Injectable({ providedIn: 'root' })
export class PcafApi {
  private readonly http = inject(HttpClient);
  methodology(): Observable<Coverage> {
    return this.http.get<Coverage>('/api/pcaf/methodology');
  }
  templates(): Observable<Record<string, Portfolio>> {
    return this.http.get<Record<string, Portfolio>>('/api/pcaf/templates');
  }
  portfolios(): Observable<Saved[]> {
    return this.http.get<Saved[]>('/api/pcaf/portfolios');
  }
  calculate(body: Portfolio): Observable<Result> {
    return this.http.post<Result>('/api/pcaf/calculate', body);
  }
  save(body: Portfolio): Observable<Saved> {
    return this.http.post<Saved>('/api/pcaf/portfolios', body);
  }
}
