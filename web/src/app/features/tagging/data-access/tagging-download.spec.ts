import { TestBed } from '@angular/core/testing';
import { TaggingDownload } from './tagging.download';
import { downloadSpies } from '../testing/tagging.harness';
describe('Native tagging browser download owner', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
  for (const bundle of [false, true])
    it(`keeps the blob, filename, click and 1,000 ms revocation without HTTP/state providers: bundle=${bundle}`, () => {
      TestBed.configureTestingModule({});
      const s = downloadSpies(),
        blob = new Blob(['native']);
      TestBed.inject(TaggingDownload).save(blob, bundle);
      expect(s.create).toHaveBeenCalledWith(blob);
      expect(s.click).toHaveBeenCalledOnce();
      const a = s.make.mock.results.find(
        (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
      )?.value as HTMLAnchorElement;
      expect(a.download).toBe(bundle ? 'openscope-esrs.zip' : 'openscope-esrs.xbrl');
      expect(a.href).toBe('blob:reference-tagging');
      expect(s.revoke).not.toHaveBeenCalled();
      const call = s.timer.mock.calls.find((c) => c[1] === 1000);
      expect(call).toBeDefined();
      if (typeof call?.[0] === 'function') call[0]();
      expect(s.revoke).toHaveBeenCalledWith('blob:reference-tagging');
    });
});
