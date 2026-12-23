import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type {
  SupplierRequest,
  Evidence,
  History,
  Preview,
  Applied,
  InvitationDraft,
  ReviewInput,
} from './suppliers.models';
@Injectable({ providedIn: 'root' })
export class SuppliersApi {
  private readonly http = inject(HttpClient);
  requests(): Observable<SupplierRequest[]> {
    return this.http.get<SupplierRequest[]>('/api/supplier-requests');
  }
  invite(body: InvitationDraft): Observable<{ portal_path: string }> {
    return this.http.post<{ portal_path: string }>('/api/supplier-requests', body);
  }
  review(id: number, body: ReviewInput): Observable<unknown> {
    return this.http.post(`/api/supplier-requests/${id}/review`, body);
  }
  revoke(id: number): Observable<unknown> {
    return this.http.post(`/api/supplier-requests/${id}/revoke`, {});
  }
  redeliver(id: number): Observable<{ portal_path: string }> {
    return this.http.post<{ portal_path: string }>(`/api/supplier-requests/${id}/delivery`, {
      delivery: 'email',
      expires_in_days: 30,
    });
  }
  evidence(id: number): Observable<Evidence[]> {
    return this.http.get<Evidence[]>(`/api/supplier-requests/${id}/evidence`);
  }
  history(id: number): Observable<History[]> {
    return this.http.get<History[]>(`/api/supplier-requests/${id}/history`);
  }
  download(id: number, fileId: string): Observable<Blob> {
    return this.http.get(`/api/supplier-requests/${id}/evidence/${fileId}/download`, {
      responseType: 'blob',
    });
  }
  preview(id: number, body: object): Observable<Preview> {
    return this.http.post<Preview>(`/api/supplier-requests/${id}/incorporation/preview`, body);
  }
  apply(id: number, body: object): Observable<Applied> {
    return this.http.post<Applied>(`/api/supplier-requests/${id}/incorporation`, body);
  }
  reverse(id: number, body: object): Observable<{ inventory_id: number }> {
    return this.http.post<{ inventory_id: number }>(
      `/api/supplier-requests/${id}/incorporation/reverse`,
      body,
    );
  }
}
