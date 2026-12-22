import { Component, input, output, signal } from '@angular/core';
import { eventValue, eventNumber, eventChecked, eventFile } from '../../../shared/ui/form-events';
import type { LedgerUploadRequest } from '../data-access/classification.models';

@Component({ selector: 'os-ledger-upload-form', templateUrl: './ledger-upload-form.html' })
export class LedgerUploadForm {
  readonly busy = input(false);
  readonly llmEnabled = input(false);
  readonly submitted = output<LedgerUploadRequest>();
  protected readonly runName = signal('Purchase ledger');
  protected readonly threshold = signal(0.85);
  protected readonly currency = signal('');
  protected readonly useLlm = signal(false);
  protected readonly ledgerFile = signal<File | null>(null);
  protected readonly value = eventValue;
  protected readonly number = eventNumber;
  protected readonly checked = eventChecked;
  protected readonly file = eventFile;
  protected submit(): void {
    const file = this.ledgerFile();
    if (!file) return;
    this.submitted.emit({
      file,
      form: {
        name: this.runName(),
        threshold: this.threshold(),
        use_llm: this.useLlm(),
        currency: this.currency() || undefined,
      },
    });
  }
}
