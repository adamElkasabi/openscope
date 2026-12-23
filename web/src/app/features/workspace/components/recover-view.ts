import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
@Component({
  selector: 'os-recover-view',
  imports: [FormsModule, RouterLink],
  templateUrl: './recover-view.html',
})
export class RecoverView {
  readonly error = input.required<string>();
  readonly message = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly complete = input.required<boolean>();
  readonly token = input.required<string>();
  readonly action = input.required<string>();
  readonly email = input.required<string>();
  readonly password = input.required<string>();
  readonly code = input.required<string>();
  readonly emailChanged = output<string>();
  readonly passwordChanged = output<string>();
  readonly codeChanged = output<string>();
  readonly requestRequested = output<string>();
  readonly finishRequested = output<void>();
}
