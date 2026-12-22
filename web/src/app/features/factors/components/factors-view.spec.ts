import { TestBed } from '@angular/core/testing';
import { FactorsView } from './factors-view';
import { REFERENCE_PAGE } from '../testing/factor.fixtures';

/** No HTTP, router, store, auth or runtime provider is available to this view. */
describe('factor presentation ownership', () => {
  it('renders existing values and emits unmodified filter drafts without transport', async () => {
    const fixture = TestBed.createComponent(FactorsView);
    const query = vi.fn();
    const scope = vi.fn();
    fixture.componentInstance.queryChanged.subscribe(query);
    fixture.componentInstance.scopeChanged.subscribe(scope);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const input = el.querySelector('input')!;
    input.value = ' diesel ';
    input.dispatchEvent(new Event('input'));
    const select = el.querySelector('select')!;
    select.value = '2';
    select.dispatchEvent(new Event('change'));
    expect(query).toHaveBeenCalledExactlyOnceWith(' diesel ');
    expect(scope).toHaveBeenCalledExactlyOnceWith('2');
  });
  it('emits reset/previous/next intent using the existing fixed page size', async () => {
    const fixture = TestBed.createComponent(FactorsView);
    fixture.componentRef.setInput('items', REFERENCE_PAGE.items);
    fixture.componentRef.setInput('offset', 50);
    fixture.componentRef.setInput('total', 101);
    const search = vi.fn();
    fixture.componentInstance.searched.subscribe(search);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    el.querySelectorAll('button')[1].click();
    el.querySelectorAll('button')[2].click();
    const submit = new Event('submit', { cancelable: true });
    el.querySelector('form')!.dispatchEvent(submit);
    expect(search.mock.calls).toEqual([[0], [100], [0]]);
    expect(submit.defaultPrevented).toBe(true);
  });
  it('shows failure alongside retained rows, without replacing the table with a loading screen', async () => {
    const fixture = TestBed.createComponent(FactorsView);
    fixture.componentRef.setInput('items', REFERENCE_PAGE.items);
    fixture.componentRef.setInput('error', 'Reference failure');
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Search failed.');
    expect(el.textContent).toContain('Reference failure');
    expect(el.textContent).toContain('Zero aggregate');
    expect(el.querySelectorAll('tbody tr')).toHaveLength(2);
  });
});
