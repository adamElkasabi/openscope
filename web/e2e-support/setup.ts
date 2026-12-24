import { rmSync, writeFileSync } from 'node:fs';

import type { FullConfig } from '@playwright/test';

/** Own the deterministic TEST scanner for the workspace browser-run lifetime only. */
export default function setup(config: FullConfig): () => void {
  const active = config.projects.some((project) => project.name === 'workspace-chromium');
  const scanner = process.env['E2E_SUPPLIER_SCANNER'];
  if (active) {
    if (!scanner) throw new Error('Workspace browser scanner path is not configured');
    // Integration fixture only: this does not claim actual malware detection.
    writeFileSync(scanner, '#!/usr/bin/env python3\nimport sys\nsys.exit(0)\n', {
      mode: 0o700,
    });
  }
  return () => {
    if (active && scanner) rmSync(scanner, { force: true });
  };
}
