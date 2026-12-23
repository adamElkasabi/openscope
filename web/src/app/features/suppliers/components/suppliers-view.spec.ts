import { TestBed } from '@angular/core/testing';
import { SuppliersView } from './suppliers-view';
import { REQUEST, ACCEPTED, CLEAN, EVENTS, PREVIEW } from '../testing/suppliers.fixtures';
describe('Native supplier workspace pure presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ imports: [SuppliersView] });
    const f = TestBed.createComponent(SuppliersView);
    for (const [k, v] of Object.entries({
      requests: [REQUEST, { ...ACCEPTED, id: 18 }],
      link: 'synthetic',
      error: '',
      notice: '',
      busy: false,
      selected: ACCEPTED,
      files: [CLEAN],
      history: EVENTS,
      allocationRequest: ACCEPTED,
      preview: PREVIEW,
      inventories: [],
      notes: { 17: 'review' },
      allocationText: '{}',
      previewInput: '{}',
      reverseText: '{}',
      model: {
        supplier: '',
        email: '',
        reporting_year: 2025,
        expires_in_days: 30,
        delivery: 'manual',
      },
    }))
      f.componentRef.setInput(k, v);
    await f.whenStable();
    return { f, view: f.componentInstance, el: f.nativeElement as HTMLElement };
  }
  it('renders without services and emits draft patches without mutating supplied values', async () => {
    const { f, view, el } = await boot();
    const draft = view.model(),
      notes = view.notes(),
      patches: unknown[] = [],
      changes: unknown[] = [];
    view.modelChanged.subscribe((v) => patches.push(v));
    view.noteChanged.subscribe((v) => changes.push(v));
    const input = el.querySelector<HTMLInputElement>('[name=supplier]')!;
    input.value = ' Raw native supplier ';
    input.dispatchEvent(new Event('input'));
    const note = el.querySelector('textarea')!;
    note.value = ' New note ';
    note.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(patches).toEqual([{ supplier: ' Raw native supplier ' }]);
    expect(changes).toEqual([{ id: 17, value: ' New note ' }]);
    expect(view.model()).toBe(draft);
    expect(draft.supplier).toBe('');
    expect(view.notes()).toBe(notes);
    expect(notes[17]).toBe('review');
  });
  it('emits the typed review, evidence/download and preview/reversal intents without orchestration', async () => {
    const { view, el } = await boot();
    const intents: unknown[] = [];
    view.reviewRequested.subscribe((v) => intents.push(['review', v]));
    view.downloadRequested.subscribe((v) => intents.push(['download', v]));
    view.previewRequested.subscribe(() => intents.push('preview'));
    view.applyRequested.subscribe(() => intents.push('apply'));
    view.reversalPrepared.subscribe((v) => intents.push(['prepare', v]));
    view.reverseRequested.subscribe(() => intents.push('reverse'));
    for (const label of [
      'Accept data',
      'Download reference-report.txt',
      'Preview inventory change',
      'Apply reviewed preview',
      'Prepare reversal of #31',
      'Create reversal snapshot',
    ])
      [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === label)!.click();
    expect(intents).toEqual([
      ['review', { request: REQUEST, decision: 'accepted' }],
      ['download', { id: 17, file: CLEAN }],
      'preview',
      'apply',
      ['prepare', EVENTS[0]],
      'reverse',
    ]);
  });
});
