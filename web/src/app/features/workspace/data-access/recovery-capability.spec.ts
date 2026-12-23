import { TestBed } from '@angular/core/testing';
import { RecoveryCapability } from './recovery.capability';
describe('Native route-local recovery fragment effects', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
  it('assigns decoded token/action before original null-state pathname-only scrub, with no retained capability copy', () => {
    TestBed.configureTestingModule({ providers: [RecoveryCapability] });
    const target = { token: '', action: '' },
      replace = vi.fn(() => expect(target).toEqual({ token: 'reference+cap', action: 'activate' }));
    vi.stubGlobal('location', {
      hash: '#token=reference%2Bcap&action=activate',
      pathname: '/recover',
      search: '?drop=1',
    });
    vi.stubGlobal('history', { replaceState: replace });
    const effects = TestBed.inject(RecoveryCapability);
    effects.capture(target);
    expect(replace).toHaveBeenCalledExactlyOnceWith(null, '', '/recover');
    expect(Object.keys(effects).some((k) => ['token', 'action'].includes(k))).toBe(false);
  });
  it('neither strips tokenless fragments nor recovers a capability after the original scrub', () => {
    TestBed.configureTestingModule({ providers: [RecoveryCapability] });
    const replace = vi.fn(),
      location = { hash: '#action=reset', pathname: '/recover' };
    vi.stubGlobal('location', location);
    vi.stubGlobal('history', { replaceState: replace });
    const effects = TestBed.inject(RecoveryCapability),
      first = { token: '', action: '' };
    effects.capture(first);
    expect(first).toEqual({ token: '', action: 'reset' });
    expect(replace).not.toHaveBeenCalled();
    location.hash = '';
    const second = { token: '', action: '' };
    effects.capture(second);
    expect(second).toEqual({ token: '', action: '' });
  });
});
