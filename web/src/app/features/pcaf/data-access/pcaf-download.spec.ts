import { TestBed } from '@angular/core/testing';
import { PcafDownload } from './pcaf.download';
import { PORTFOLIO, RESULT } from '../testing/pcaf.fixtures';
import { readBlob } from '../testing/pcaf.harness';
describe('Native PCAF browser download effects', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
  it('owns the exact formatted payload, filename, click and delayed revocation without state/HTTP providers', async () => {
    TestBed.configureTestingModule({});
    const create = vi.fn<(blob: Blob) => string>(() => 'blob:native-pcaf'),
      revoke = vi.fn<(url: string) => void>();
    vi.stubGlobal(
      'URL',
      Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }),
    );
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {}),
      make = vi.spyOn(document, 'createElement'),
      timer = vi.spyOn(globalThis, 'setTimeout');
    TestBed.inject(PcafDownload).save(PORTFOLIO, RESULT);
    expect(create).toHaveBeenCalledOnce();
    const blob = create.mock.calls[0][0];
    expect(blob.type).toBe('application/json');
    expect(await readBlob(blob)).toBe(JSON.stringify({ data: PORTFOLIO, result: RESULT }, null, 2));
    const link = make.mock.results.find(
      (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
    )?.value as HTMLAnchorElement;
    expect(link.href).toBe('blob:native-pcaf');
    expect(link.download).toBe('pcaf-input-result.json');
    expect(click).toHaveBeenCalledOnce();
    expect(revoke).not.toHaveBeenCalled();
    const scheduled = timer.mock.calls.find((c) => c[1] === 1000);
    expect(scheduled).toBeDefined();
    if (typeof scheduled?.[0] === 'function') scheduled[0]();
    expect(revoke).toHaveBeenCalledWith('blob:native-pcaf');
  });
});
