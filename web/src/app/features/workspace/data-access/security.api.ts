import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { WorkspaceUser, SessionInfo } from './workspace.models';
@Injectable({ providedIn: 'root' })
export class SecurityApi {
  private readonly http = inject(HttpClient);
  sessions() {
    return this.http.get<SessionInfo[]>('/api/auth/sessions');
  }
  setup(body: { current_password: string }) {
    return this.http.post<{ secret: string }>('/api/auth/mfa/setup', body);
  }
  confirm(body: { code: string }) {
    return this.http.post<{ user: WorkspaceUser; recovery_codes: string[] }>(
      '/api/auth/mfa/confirm',
      body,
    );
  }
  mutate(path: string, body: object) {
    return this.http.post(path, body);
  }
  revoke() {
    return this.http.post('/api/auth/sessions/revoke', {});
  }
}
