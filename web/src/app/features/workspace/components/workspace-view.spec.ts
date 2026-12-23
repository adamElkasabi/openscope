import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AccountView } from './account-view';
import { SecurityView } from './security-view';
import { RecoverView } from './recover-view';
import { ADMIN } from '../testing/workspace.fixtures';
describe('Native workspace presentation without HTTP, AuthService, route state or browser capability services', () => {
  beforeEach(() => TestBed.configureTestingModule({ providers: [provideRouter([])] }));
  it('account emits scalar/login/toggle intents, but retains original shared invitation draft mutation identity', async () => {
    const f = TestBed.createComponent(AccountView),
      v = f.componentInstance,
      draft = { email: '', password: 'never posted', role: 'member' };
    for (const [k, value] of Object.entries({
      error: '',
      message: '',
      busy: false,
      members: [],
      registering: false,
      email: 'original',
      password: '',
      totpCode: '',
      workspace: '',
      enabled: true,
      user: null,
      registrationEnabled: true,
      member: draft,
    }))
      f.componentRef.setInput(k, value);
    await f.whenStable();
    const events: unknown[] = [];
    v.emailChanged.subscribe((x) => events.push(x));
    v.registeringChanged.subscribe((x) => events.push(x));
    v.submitRequested.subscribe(() => events.push('submit'));
    const el = f.nativeElement as HTMLElement,
      email = el.querySelector<HTMLInputElement>('[name=email]')!;
    email.value = 'raw@example.invalid';
    email.dispatchEvent(new Event('input'));
    [...el.querySelectorAll('button')]
      .find((b) => b.textContent?.includes('New workspace'))!
      .click();
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    expect(events).toEqual(['raw@example.invalid', true, 'submit']);
    expect(v.email()).toBe('original');
    expect(v.registering()).toBe(false);
    f.componentRef.setInput('user', ADMIN);
    await f.whenStable();
    const member = el.querySelector<HTMLInputElement>('[name=memberEmail]')!;
    member.value = 'invite@example.invalid';
    member.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(v.member()).toBe(draft);
    expect(draft.email).toBe('invite@example.invalid');
    expect(draft.password).toBe('never posted');
  });
  it('security emits dismiss/setup intents without mutating supplied codes or credentials', async () => {
    const f = TestBed.createComponent(SecurityView),
      v = f.componentInstance,
      codes = ['reference recovery'];
    for (const [k, value] of Object.entries({
      error: '',
      message: '',
      busy: false,
      secret: 'reference setup',
      recoveryCodes: codes,
      sessions: [],
      password: 'supplied password',
      code: '',
      oldPassword: '',
      newPassword: '',
      factorCode: '',
      disablePassword: '',
      disableCode: '',
      user: ADMIN,
      databaseIsolation: 'orm-only-sqlite',
    }))
      f.componentRef.setInput(k, value);
    await f.whenStable();
    const events: unknown[] = [];
    v.codesDismissed.subscribe(() => events.push('dismiss'));
    v.setupRequested.subscribe(() => events.push('setup'));
    const el = f.nativeElement as HTMLElement;
    [...el.querySelectorAll('button')]
      .find((b) => b.textContent?.includes('I have saved'))!
      .click();
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    expect(events).toEqual(['dismiss', 'setup']);
    expect(v.recoveryCodes()).toBe(codes);
    expect(codes).toEqual(['reference recovery']);
    expect(v.password()).toBe('supplied password');
  });
  it('recovery emits request/complete/password intents without capturing a fragment or changing supplied data', async () => {
    const f = TestBed.createComponent(RecoverView),
      v = f.componentInstance;
    for (const [k, value] of Object.entries({
      error: '',
      message: '',
      busy: false,
      complete: false,
      token: '',
      action: '',
      email: 'reference@example.invalid',
      password: '',
      code: '',
    }))
      f.componentRef.setInput(k, value);
    await f.whenStable();
    const events: unknown[] = [];
    v.requestRequested.subscribe((x) => events.push(x));
    v.finishRequested.subscribe(() => events.push('finish'));
    v.passwordChanged.subscribe((x) => events.push(x));
    const el = f.nativeElement as HTMLElement;
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    [...el.querySelectorAll('button')].find((b) => b.textContent?.includes('Resend'))!.click();
    f.componentRef.setInput('token', 'reference-capability');
    f.componentRef.setInput('action', 'reset');
    await f.whenStable();
    const p = el.querySelector<HTMLInputElement>('[name=newPassword]')!;
    p.value = ' Raw new password ';
    p.dispatchEvent(new Event('input'));
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    expect(events).toEqual(['recovery', 'verification', ' Raw new password ', 'finish']);
    expect(v.password()).toBe('');
    expect(v.token()).toBe('reference-capability');
  });
});
