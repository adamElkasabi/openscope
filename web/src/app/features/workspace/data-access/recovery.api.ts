import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { RecoveryCompletion } from './workspace.models';
@Injectable({ providedIn: 'root' })
export class RecoveryApi {
  private readonly http = inject(HttpClient);
  request(kind: string, body: { email: string }) {
    return this.http.post<{ status: string }>(`/api/auth/${kind}/request`, body);
  }
  complete(path: string, body: RecoveryCompletion) {
    return this.http.post<{ status: string }>('/api/auth/' + path, body);
  }
}
