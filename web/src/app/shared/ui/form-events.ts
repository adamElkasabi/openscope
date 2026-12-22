/** Preserve native form event values, including NaN and the first-file/null distinction. */
export function eventValue(event: Event): string {
  return (event.target as HTMLInputElement).value;
}
export function eventNumber(event: Event): number {
  return (event.target as HTMLInputElement).valueAsNumber;
}
export function eventChecked(event: Event): boolean {
  return (event.target as HTMLInputElement).checked;
}
export function eventFile(event: Event): File | null {
  return (event.target as HTMLInputElement).files?.[0] ?? null;
}
