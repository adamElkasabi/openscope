import { TestBed } from '@angular/core/testing';
import { ScenarioStorage } from './scenario.storage';
import { SCENARIO } from '../testing/planning.fixtures';
describe('native planning browser persistence boundary', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });
  it('uses the exact per-inventory browser key and isolates scenarios', () => {
    const storage = TestBed.inject(ScenarioStorage);
    storage.write(7, SCENARIO);
    storage.write(9, { ...SCENARIO, name: 'Nine' });
    expect(storage.read(7)).toEqual(SCENARIO);
    expect(storage.read(9)?.name).toBe('Nine');
    expect(localStorage.getItem('openscope.scenario.7')).toBe(JSON.stringify(SCENARIO));
  });
  it('does not store a draft without a selected inventory', () => {
    const storage = TestBed.inject(ScenarioStorage);
    const write = vi.spyOn(Storage.prototype, 'setItem');
    storage.write(null, SCENARIO);
    expect(write).not.toHaveBeenCalled();
  });
  it('retains JSON null/falsy parsing and malformed-storage fallbacks', () => {
    const storage = TestBed.inject(ScenarioStorage);
    for (const raw of ['null', 'false', '0', '""']) {
      localStorage.setItem('openscope.scenario.7', raw);
      expect(storage.read(7)).toEqual(JSON.parse(raw));
    }
    localStorage.setItem('openscope.scenario.7', '{bad');
    expect(storage.read(7)).toBeNull();
  });
});
