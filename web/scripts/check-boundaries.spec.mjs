import assert from 'node:assert/strict';
import test from 'node:test';
import { checkSource } from './check-boundaries.mjs';

for (const [file, source] of [
  ['features/inventories/components/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  [
    'features/inventories/components/bad.ts',
    "import { Router as Navigation } from '@angular/router';",
  ],
  [
    'features/inventories/components/bad.ts',
    "import { InventoryApi } from '../data-access/inventory.api';",
  ],
  [
    'features/inventories/components/bad.ts',
    "import { OverviewState } from '../state/overview.state';",
  ],
  [
    'features/inventories/components/bad.ts',
    "import { AuthService } from '../../../core/auth/auth.service';",
  ],
  ['features/inventories/state/bad.ts', "import { Router } from '@angular/router';"],
  ['features/inventories/state/bad.ts', "export { LinesPage } from '../pages/lines';"],
  [
    'features/inventories/data-access/bad.ts',
    "import { OverviewState } from '../state/overview.state';",
  ],
  [
    'features/inventories/pages/bad.ts',
    "import { InventoryApi } from '../data-access/inventory.api';",
  ],
  [
    'core/api/bad.ts',
    "import { InventoryApi } from '../../features/inventories/data-access/inventory.api';",
  ],
  ['shared/charts/bad.ts', "import { ThemeService } from '../../core/theme/theme.service';"],
  ['shared/charts/bad.ts', "import { Injectable } from '@angular/core';"],
  ['app.routes.ts', "const page = () => import('./pages/overview');"],
  ['pages/bad.ts', "import { ApiService } from '../api/api.service';"],
]) {
  test(`rejects reverse/removed dependency: ${file}: ${source}`, () => {
    assert.ok(checkSource(file, source).length > 0);
  });
}
for (const [file, source] of [
  [
    'features/inventories/components/good.ts',
    "import type { Line } from '../data-access/inventory.models';",
  ],
  ['features/inventories/components/good.ts', "import { RouterLink } from '@angular/router';"],
  ['features/inventories/pages/good.ts', "import { LinesState } from '../state/lines.state';"],
  [
    'features/inventories/state/good.ts',
    "import { InventoryApi } from '../data-access/inventory.api';",
  ],
  ['shared/charts/good.ts', "import type { ChartTokens } from './tokens';"],
  ['app.routes.ts', "const page = () => import('./features/inventories/pages/overview');"],
  [
    'features/inventories/state/good.spec.ts',
    "import { HttpTestingController } from '@angular/common/http/testing';",
  ],
]) {
  test(`allows intended dependency: ${file}: ${source}`, () => {
    assert.deepEqual(checkSource(file, source), []);
  });
}

// Step 14b extends the same actual owners, not only inventories' path spelling.
for (const source of [
  "import { HttpClient } from '@angular/common/http';",
  "import { Router as Navigation } from '@angular/router';",
  "import { FactorsApi } from '../data-access/factor.api';",
  "import { FactorsState } from '../state/factors.state';",
  "import { AuthService } from '../../../core/auth/auth.service';",
  "export { FactorsPage } from '../pages/factors';",
  "const view = () => import('../state/factors.state');",
]) {
  test(`rejects factors presentation dependency: ${source}`, () => {
    assert.ok(checkSource('features/factors/components/bad.ts', source).length > 0);
  });
}
for (const [file, source] of [
  ['features/factors/state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/factors/state/bad.ts', "import { ApiService } from '../../../core/api/api.service';"],
  [
    'features/inventories/components/bad.ts',
    "import type { Factor } from '../../factors/data-access/factor.models';",
  ],
  ['features/factors/state/bad.ts', "import { FactorsView } from '../components/factors-view';"],
  ['features/factors/pages/bad.ts', "import { FactorsApi } from '../data-access/factor.api';"],
  ['features/factors/data-access/bad.ts', "export { FactorsState } from '../state/factors.state';"],
  [
    'features/factors/state/bad.ts',
    "import { LinesState } from '../../inventories/state/lines.state';",
  ],
  [
    'features/factors/components/bad.ts',
    "import type { Line } from '../../inventories/data-access/inventory.models';",
  ],
  [
    'core/api/bad.ts',
    "export type { Factor } from '../../features/factors/data-access/factor.models';",
  ],
  ['app.routes.ts', "const page = () => import('./pages/factors');"],
]) {
  test(`rejects factors reverse/removed owner: ${file}: ${source}`, () => {
    assert.ok(checkSource(file, source).length > 0);
  });
}
for (const [file, source] of [
  [
    'features/factors/components/good.ts',
    "import type { Factor } from '../data-access/factor.models';",
  ],
  ['features/factors/state/good.ts', "import { FactorsApi } from '../data-access/factor.api';"],
  ['features/factors/pages/good.ts', "import { FactorsState } from '../state/factors.state';"],
  ['app.routes.ts', "const page = () => import('./features/factors/pages/factors');"],
]) {
  test(`allows factors native owner: ${file}: ${source}`, () => {
    assert.deepEqual(checkSource(file, source), []);
  });
}
