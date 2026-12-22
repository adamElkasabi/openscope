import { Injectable } from '@angular/core';

const REVIEWER_KEY = 'openscope.reviewer';

@Injectable({ providedIn: 'root' })
export class ReviewerStorage {
  read(): string {
    try {
      return localStorage.getItem(REVIEWER_KEY) ?? '';
    } catch {
      return '';
    }
  }
  write(v: string): void {
    try {
      localStorage.setItem(REVIEWER_KEY, v);
    } catch {
      /* storage unavailable */
    }
  }
}
