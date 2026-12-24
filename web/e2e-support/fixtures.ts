import AxeBuilder from '@axe-core/playwright';
import { expect, test as base, type Page } from '@playwright/test';

/**
 * Every test fails if the page logs a console error, throws, or hits a Content-Security-Policy
 * violation, so runtime regressions surface even in tests that check something else.
 */
interface ExpectedHttpError {
  path: string;
  status: number;
}

export const test = base.extend<{
  errors: string[];
  expectedHttpErrors: ExpectedHttpError[];
}>({
  expectedHttpErrors: [[], { option: true }],
  errors: [
    async ({ page, context, expectedHttpErrors }, use) => {
      const errors: string[] = [];
      const observe = (target: Page) => {
        target.on('console', (m) => {
          if (m.type() !== 'error') return;
          // Only explicitly declared negative HTTP cases may emit the browser's
          // built-in failed-resource message. JS errors and CSP are never exempt.
          const expected = expectedHttpErrors.some(
            ({ path, status }) =>
              m.location().url.split('?')[0].endsWith(path) &&
              m.text().startsWith('Failed to load resource:') &&
              m.text().includes(`status of ${status}`),
          );
          if (!expected) errors.push(m.text());
        });
        target.on('pageerror', (e) => errors.push(e.message));
      };
      observe(page);
      context.on('page', observe);
      await use(errors);
      context.off('page', observe);
      expect(errors, 'console errors / CSP violations').toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };

/** Run axe-core (WCAG 2.1 AA + best practice) and return a readable list of violations. */
export async function axeViolations(page: Page): Promise<string[]> {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'])
    .analyze();
  return results.violations.map(
    (v) =>
      `${v.id} (${v.impact}): ${v.help} → ${v.nodes.map((n) => n.target.join(' ')).join(', ')}`,
  );
}

export const PAGES: { name: string; path: string; ready: (p: Page) => Promise<unknown> }[] = [
  { name: 'overview', path: '/overview', ready: (p) => p.locator('canvas').first().waitFor() },
  {
    name: 'review',
    path: '/review',
    ready: (p) => p.locator('table.data tbody tr').first().waitFor(),
  },
  {
    name: 'pathways',
    path: '/pathways',
    ready: async (p) => {
      await p.getByRole('button', { name: 'Load demo scenario' }).click();
      await p.locator('canvas').first().waitFor();
    },
  },
  {
    name: 'disclosure',
    path: '/disclosure',
    ready: (p) => p.locator('table.data tbody tr').first().waitFor(),
  },
  {
    name: 'factors',
    path: '/factors',
    ready: (p) => p.locator('table.data tbody tr').first().waitFor(),
  },
  { name: 'upload', path: '/upload', ready: (p) => p.locator('form').first().waitFor() },
];
