/** Pull a readable message out of an HttpErrorResponse. */
export function errorMessage(err: unknown): string {
  const e = err as { error?: { detail?: unknown }; message?: string; status?: number };
  const detail = e?.error?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d?.msg ?? String(d)).join('; ');
  if (e?.status === 0) return 'Cannot reach the openscope API. Is the server running?';
  return e?.message ?? 'Something went wrong';
}
