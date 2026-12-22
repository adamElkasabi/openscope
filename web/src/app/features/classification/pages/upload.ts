import { Component, inject } from '@angular/core';
import { Router } from '@angular/router';
import { Notice } from '../../../shared/ui/ui';
import { InventoryUploadForm } from '../../inventories/components/upload-form';
import { LedgerUploadForm } from '../components/ledger-upload-form';
import { UploadState } from '../state/upload.state';
import type {
  InventoryUploadRequest,
  LedgerUploadRequest,
} from '../data-access/classification.models';

@Component({
  selector: 'os-upload',
  imports: [Notice, InventoryUploadForm, LedgerUploadForm],
  providers: [UploadState],
  templateUrl: './upload.html',
})
export class UploadPage {
  protected readonly state = inject(UploadState);
  private readonly router = inject(Router);
  protected uploadActivities(request: InventoryUploadRequest): void {
    this.state.uploadActivities(request, (id) => this.router.navigate(['/overview', String(id)]));
  }
  protected uploadLedger(request: LedgerUploadRequest): void {
    this.state.uploadLedger(request, (id) => this.router.navigate(['/review', String(id)]));
  }
}
