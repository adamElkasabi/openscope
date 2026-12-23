import type { AuthState, WorkspaceUser } from './workspace.reference-models';
export const ADMIN: WorkspaceUser = {
  id: 'reference-admin',
  email: 'admin@example.invalid',
  role: 'admin',
  workspace_id: 'reference-workspace',
  workspace: 'Reference private workspace',
  email_verified: true,
  mfa_enrolled: false,
};
export const MEMBER: WorkspaceUser = { ...ADMIN, id: 'reference-member', role: 'member' };
export const ENROLLED: WorkspaceUser = { ...ADMIN, mfa_enrolled: true };
export const SESSIONS = [
  { expires_at: 1900000000, current: true, mfa_authenticated: true },
  { expires_at: 1900000100, current: false, mfa_authenticated: false },
];
export function status(user: WorkspaceUser | null = ADMIN): AuthState {
  return {
    auth_enabled: true,
    user,
    registration_enabled: true,
    require_mfa: true,
    mfa_authenticated: false,
    database_isolation: 'orm-only-sqlite',
  };
}
