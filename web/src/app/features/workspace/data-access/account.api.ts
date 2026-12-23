import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { WorkspaceUser, InvitationDraft } from './workspace.models';
@Injectable({ providedIn: 'root' })
export class AccountApi {
  private readonly http = inject(HttpClient);
  members() {
    return this.http.get<WorkspaceUser[]>('/api/auth/members');
  }
  invite(body: Pick<InvitationDraft, 'email' | 'role'>) {
    return this.http.post('/api/auth/invitations', body);
  }
}
