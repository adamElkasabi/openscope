import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from '../../../core/api/params';
import type {
  Run,
  RunLine,
  ReviewIn,
  Audit,
  ExportOut,
  LedgerUploadValues,
} from './classification.models';

@Injectable({ providedIn: 'root' })
export class ClassificationApi {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';
  runs(): Observable<Run[]> {
    return this.http.get<Run[]>(`${this.base}/classification-runs`);
  }

  run(id: number): Observable<Run> {
    return this.http.get<Run>(`${this.base}/classification-runs/${id}`);
  }

  runLines(id: number, status?: string | null): Observable<RunLine[]> {
    return this.http.get<RunLine[]>(`${this.base}/classification-runs/${id}/lines`, {
      params: params({ status }),
    });
  }

  uploadLedger(file: File, form: LedgerUploadValues): Observable<Run> {
    const body = new FormData();
    body.append('file', file);
    body.append('name', form.name);
    body.append('threshold', String(form.threshold));
    body.append('use_llm', String(form.use_llm));
    if (form.currency) body.append('currency', form.currency);
    return this.http.post<Run>(`${this.base}/classification-runs`, body);
  }

  review(runId: number, lineId: string, body: ReviewIn): Observable<RunLine> {
    return this.http.post<RunLine>(
      `${this.base}/classification-runs/${runId}/lines/${encodeURIComponent(lineId)}/review`,
      body,
    );
  }

  audit(runId: number): Observable<Audit[]> {
    return this.http.get<Audit[]>(`${this.base}/classification-runs/${runId}/audit`);
  }

  exportRun(runId: number, name: string): Observable<ExportOut> {
    return this.http.post<ExportOut>(`${this.base}/classification-runs/${runId}/export`, {
      name,
    });
  }
}
