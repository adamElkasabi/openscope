import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Portal, Submission } from './supplier-portal.models';
/** Stateless transport: the capability is supplied per call, never retained in a root service. */
@Injectable({ providedIn: 'root' })
export class SupplierPortalApi {
  private readonly http = inject(HttpClient);
  private headers(token: string) {
    return { Authorization: 'Bearer ' + token };
  }
  request(token: string): Observable<Portal> {
    return this.http.get<Portal>('/api/supplier-portal/request', { headers: this.headers(token) });
  }
  upload(token: string, file: File): Observable<unknown> {
    const data = new FormData();
    data.append('file', file);
    return this.http.post('/api/supplier-portal/evidence', data, { headers: this.headers(token) });
  }
  withdraw(token: string, id: string): Observable<unknown> {
    return this.http.post(
      `/api/supplier-portal/evidence/${id}/withdraw`,
      {},
      { headers: this.headers(token) },
    );
  }
  download(token: string, id: string): Observable<Blob> {
    return this.http.get(`/api/supplier-portal/evidence/${id}/download`, {
      headers: this.headers(token),
      responseType: 'blob',
    });
  }
  submit(token: string, body: Submission): Observable<unknown> {
    return this.http.post('/api/supplier-portal/request', body, { headers: this.headers(token) });
  }
}
