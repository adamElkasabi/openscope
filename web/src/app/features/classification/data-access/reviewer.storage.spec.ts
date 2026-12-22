import { TestBed } from '@angular/core/testing';
import { ReviewerStorage } from './reviewer.storage';

describe('native reviewer browser storage adapter', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.removeItem('openscope.reviewer');
  });
  it('keeps the exact existing key and untrimmed value, including empty fallback', () => {
    const storage = TestBed.inject(ReviewerStorage);
    localStorage.removeItem('openscope.reviewer');
    expect(storage.read()).toBe('');
    storage.write(' Alice ');
    expect(localStorage.getItem('openscope.reviewer')).toBe(' Alice ');
    expect(storage.read()).toBe(' Alice ');
  });
  it('returns the original empty fallback when browser reads are unavailable', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('Unavailable');
    });
    expect(TestBed.inject(ReviewerStorage).read()).toBe('');
  });
  it('does not turn unavailable browser writes into a workflow error', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('Unavailable');
    });
    expect(() => TestBed.inject(ReviewerStorage).write('Alice')).not.toThrow();
  });
});
