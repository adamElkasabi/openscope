import { errorMessage } from './errors';

/** Preserve existing readable-error precedence; this is not response-schema validation. */
describe('shared error projection', () => {
  for (const [error, expected] of [
    [{ error: { detail: 'Private boundary' }, status: 0, message: 'generic' }, 'Private boundary'],
    [{ error: { detail: [{ msg: 'First' }, 'Second'] } }, 'First; Second'],
    [{ error: { detail: [] }, message: 'generic' }, ''],
    [{ status: 0 }, 'Cannot reach the openscope API. Is the server running?'],
    [{ message: 'Generic detail' }, 'Generic detail'],
    [null, 'Something went wrong'],
    [undefined, 'Something went wrong'],
  ] as const) {
    it(`retains ${JSON.stringify(error)} precedence`, () =>
      expect(errorMessage(error)).toBe(expected));
  }
});
