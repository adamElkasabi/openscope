import { TestBed } from '@angular/core/testing';
import { TargetsPanel } from './targets-panel';
import { TARGETS } from '../testing/planning.fixtures';

describe('planning targets presentation preflight contracts', () => {
  it('renders original blocker readiness, warning/info messages and basis', async () => {
    const fixture = TestBed.createComponent(TargetsPanel);
    fixture.componentRef.setInput('data', TARGETS);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('1 blocker');
    expect(el.textContent).toContain('Reference blocker');
    expect(el.textContent).not.toContain('Reference basis');
    expect(el.textContent).toContain('market');
  });
  it('renders no blockers without treating warnings as blockers', async () => {
    const fixture = TestBed.createComponent(TargetsPanel);
    fixture.componentRef.setInput('data', {
      ...TARGETS,
      checks: [{ code: 'WARN', level: 'warning', message: 'Warning only' }],
    });
    await fixture.whenStable();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('no blockers');
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Warning.');
  });
  it('emits each download format without transport or navigation providers', async () => {
    const fixture = TestBed.createComponent(TargetsPanel);
    fixture.componentRef.setInput('data', TARGETS);
    const emit = vi.spyOn(fixture.componentInstance.download, 'emit');
    await fixture.whenStable();
    for (const button of (fixture.nativeElement as HTMLElement).querySelectorAll('button'))
      button.click();
    expect(emit.mock.calls.map((args) => args[0])).toEqual(['md', 'csv', 'json']);
  });
});
