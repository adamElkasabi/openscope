import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import type { Catalog, Tagging, Validation } from './tagging.models';
@Injectable({ providedIn: 'root' })
export class TaggingApi {
  private readonly http = inject(HttpClient);
  catalog(): Observable<Catalog> {
    return this.http.get<Catalog>('/api/xbrl/taxonomies');
  }
  coverage(inventoryId: number, params: Record<string, string>): Observable<Tagging> {
    return this.http.get<Tagging>(`/api/inventories/${inventoryId}/disclosure/tagging`, { params });
  }
  validate(inventoryId: number, params: Record<string, string>): Observable<Validation> {
    return this.http.get<Validation>(`/api/inventories/${inventoryId}/disclosure/xbrl/validation`, {
      params,
    });
  }
  download(
    inventoryId: number | null,
    bundle: boolean,
    params: Record<string, string>,
  ): Observable<Blob> {
    return this.http.get(
      `/api/inventories/${inventoryId}/disclosure/xbrl${bundle ? '/bundle' : ''}`,
      { params, responseType: 'blob' },
    );
  }
}
