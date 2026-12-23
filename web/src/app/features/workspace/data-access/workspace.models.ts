export type { WorkspaceUser } from '../../../core/auth/auth.models';
export interface SessionInfo {
  expires_at: number;
  current: boolean;
  mfa_authenticated: boolean;
}
export interface InvitationDraft {
  email: string;
  password: string;
  role: string;
}
export interface RecoveryCompletion {
  token: string;
  new_password?: string;
  totp_code?: string | null;
}
