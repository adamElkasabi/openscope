import { TestBed } from '@angular/core/testing';
import { SupplierBrowser } from './supplier.browser';
import { SupplierPortalCapability } from './supplier-portal.capability';
import { uploadEvent, downloadSpies, expectDownload } from '../testing/suppliers.harness';
describe('Native supplier browser adapters', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    history.replaceState(null, '', '/');
  });
  it('owns original object URL/filename/click/delayed revocation without state/HTTP providers', () => {
    TestBed.configureTestingModule({});
    const browser = TestBed.inject(SupplierBrowser),
      s = downloadSpies(),
      blob = new Blob(['native']);
    browser.download(blob, 'raw filename.txt');
    expectDownload(s, blob, 'raw filename.txt');
    expect(browser.absoluteLink('/supplier-portal#token=synthetic')).toBe(
      location.origin + '/supplier-portal#token=synthetic',
    );
  });
  it('captures first file or null and resets the exact input only when requested', () => {
    TestBed.configureTestingModule({});
    const browser = TestBed.inject(SupplierBrowser),
      file = new File(['native'], 'native.txt'),
      { input, event } = uploadEvent([file, new File(['other'], 'other.txt')]);
    const reset = vi.spyOn(input, 'value', 'set');
    const selection = browser.uploadSelection(event);
    expect(selection?.file).toBe(file);
    expect(reset).not.toHaveBeenCalled();
    selection?.reset();
    expect(reset).toHaveBeenCalledWith('');
    expect(browser.uploadSelection(uploadEvent().event)).toBeNull();
  });
  it('does not make the invitation capability a root singleton or persist it; clear preserves query/history state', () => {
    TestBed.configureTestingModule({});
    expect(() => TestBed.inject(SupplierPortalCapability)).toThrow();
    history.replaceState({ native: true }, '', '/supplier-portal?keep=1#token=one%2Btwo');
    const storage = vi.spyOn(Storage.prototype, 'setItem'),
      adapter = new SupplierPortalCapability();
    expect(adapter.token).toBe('one+two');
    expect(location.hash).toContain('token');
    adapter.clearFragment();
    expect(location.pathname + location.search + location.hash).toBe('/supplier-portal?keep=1');
    expect(history.state).toEqual({ native: true });
    expect(adapter.token).toBe('one+two');
    expect(new SupplierPortalCapability().token).toBe('');
    expect(storage).not.toHaveBeenCalled();
  });
});
