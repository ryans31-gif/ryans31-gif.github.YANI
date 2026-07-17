import { describe, expect, it } from 'vitest';

import { getStatusMessage } from '../status';

describe('getStatusMessage', () => {
  it('returns a stable, user-facing status', () => {
    expect(getStatusMessage()).toBe('Yani AI extension is ready.');
  });
});
