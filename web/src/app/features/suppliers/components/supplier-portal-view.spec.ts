import { TestBed } from '@angular/core/testing';
import { SupplierPortalView } from './supplier-portal-view';
import { PORTAL, SUBMISSION, CLEAN } from '../testing/suppliers.fixtures';
import { uploadEvent } from '../testing/suppliers.harness';
describe('Native supplier portal pure presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ imports: [SupplierPortalView] });
    const f = TestBed.createComponent(SupplierPortalView),
      model = structuredClone(SUBMISSION);
    for (const [k, v] of Object.entries({
      portal: PORTAL,
      error: '',
      notice: '',
      busy: false,
      editable: true,
      model,
      evidenceUrl: '',
    }))
      f.componentRef.setInput(k, v);
    await f.whenStable();
    return { f, view: f.componentInstance, el: f.nativeElement as HTMLElement, model };
  }
  it('renders without any capability/HTTP/state service and emits null/zero/string/boolean patches without input mutation', async () => {
    const { f, view, el, model } = await boot(),
      patches: unknown[] = [];
    view.modelChanged.subscribe((v) => patches.push(v));
    const scope = el.querySelector<HTMLInputElement>('[name=s1]')!;
    scope.value = '';
    scope.dispatchEvent(new Event('input'));
    scope.value = '0';
    scope.dispatchEvent(new Event('input'));
    const contact = el.querySelector<HTMLInputElement>('[name=contact]')!;
    contact.value = ' Raw contact ';
    contact.dispatchEvent(new Event('input'));
    const check = el.querySelector<HTMLInputElement>('[name=assured]')!;
    check.checked = true;
    check.dispatchEvent(new Event('change'));
    await f.whenStable();
    expect(patches).toEqual([
      { scope1_tco2e: null },
      { scope1_tco2e: 0 },
      { contact_name: ' Raw contact ' },
      { assured: true },
    ]);
    expect(model).toEqual(SUBMISSION);
  });
  it('emits attachment, upload, refresh, download, withdrawal and submit intents without token access', async () => {
    const { view, el } = await boot(),
      intents: unknown[] = [];
    view.attachmentChanged.subscribe((v) => intents.push(['attach', v]));
    view.uploadRequested.subscribe((v) => intents.push(['upload', v]));
    view.refreshRequested.subscribe(() => intents.push('refresh'));
    view.downloadRequested.subscribe((v) => intents.push(['download', v]));
    view.withdrawalRequested.subscribe((v) => intents.push(['withdraw', v]));
    view.submissionRequested.subscribe(() => intents.push('submit'));
    const attach = el.querySelector<HTMLInputElement>('input[type=checkbox]:not([name])')!;
    attach.checked = false;
    attach.dispatchEvent(new Event('change'));
    const { event } = uploadEvent([new File(['native'], 'native.txt')]);
    view.uploadRequested.emit(event);
    for (const label of [
      'Refresh scan status',
      'Download reference-report.txt',
      'Withdraw reference-report.txt',
    ])
      [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === label)!.click();
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    expect(intents).toEqual([
      ['attach', { id: CLEAN.id, checked: false }],
      ['upload', event],
      'refresh',
      ['download', CLEAN],
      ['withdraw', CLEAN],
      'submit',
    ]);
  });
});
