import { Component, inject } from '@angular/core';
import { PcafView } from '../components/pcaf-view';
import { PcafState } from '../state/pcaf.state';
@Component({
  selector: 'os-pcaf',
  imports: [PcafView],
  providers: [PcafState],
  template: `<os-pcaf-view
    [error]="state.error()"
    [busy]="state.busy()"
    [result]="state.result()"
    [saved]="state.saved()"
    [coverage]="state.coverage()"
    [templateNames]="state.templateNames()"
    [selectedTemplate]="state.selectedTemplate"
    [input]="state.input"
    (templateChanged)="state.selectedTemplate = $event"
    (inputChanged)="state.input = $event"
    (templateRequested)="state.useTemplate()"
    (calculationRequested)="state.calculate($event)"
    (savedSelected)="state.load($event)"
    (downloadRequested)="state.download()"
  />`,
})
export class PcafPage {
  protected readonly state = inject(PcafState);
}
