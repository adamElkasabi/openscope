export interface WorkspaceUser {
  id: string;
  email: string;
  role: 'admin' | 'member' | 'viewer';
  workspace_id: string;
  workspace: string;
  mfa_enrolled: boolean;
  email_verified: boolean;
  mfa_required?: boolean;
}
export interface AuthState {
  auth_enabled: boolean;
  user: WorkspaceUser | null;
  registration_enabled: boolean;
  require_mfa: boolean;
  mfa_authenticated: boolean;
  database_isolation: string;
}
export interface SessionInfo {
  expires_at: number;
  current: boolean;
  mfa_authenticated: boolean;
}
