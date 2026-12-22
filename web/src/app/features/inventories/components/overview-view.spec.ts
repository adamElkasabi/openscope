import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { InventoryOverviewView } from './overview-view';
import { ThemeService } from '../../../core/theme/theme.service';

describe('inventory overview presentation', () => {
  beforeEach(() => TestBed.configureTestingModule({ providers: [provideRouter([])] }));

  it('emits demo intent from the original empty state without needing any HTTP provider', async () => {
    const fixture = TestBed.createComponent(InventoryOverviewView);
    fixture.componentRef.setInput('tokens', TestBed.inject(ThemeService).tokens());
    fixture.componentRef.setInput('loaded', true);
    let calls = 0;
    fixture.componentInstance.demoRequested.subscribe(() => calls++);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('No inventories yet');
    el.querySelector('button')!.click();
    expect(calls).toBe(1);
    fixture.componentRef.setInput('busy', true);
    await fixture.whenStable();
    expect(el.querySelector('button')?.disabled).toBe(true);
    expect(el.textContent).toContain('Loading…');
  });

  it('preserves visible failure precedence over a loaded empty state', async () => {
    const fixture = TestBed.createComponent(InventoryOverviewView);
    fixture.componentRef.setInput('tokens', TestBed.inject(ThemeService).tokens());
    fixture.componentRef.setInput('loaded', true);
    fixture.componentRef.setInput('error', 'Reference failure');
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Could not load data.');
    expect(el.textContent).toContain('Reference failure');
    expect(el.textContent).not.toContain('No inventories yet');
  });
});
