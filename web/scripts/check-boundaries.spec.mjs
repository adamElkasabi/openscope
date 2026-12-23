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

// Step 14c: actual classification ownership plus narrow mixed-upload composition.
for (const source of [
  "import { HttpClient } from '@angular/common/http';",
  "import { Router as Navigation } from '@angular/router';",
  "import { ClassificationApi } from '../data-access/classification.api';",
  "import { ReviewState } from '../state/review.state';",
  "import { ReviewerStorage } from '../data-access/reviewer.storage';",
  "import { inject } from '@angular/core';",
  "export { ReviewPage } from '../pages/review';",
  "const state = () => import('../state/review.state');",
  "localStorage.getItem('openscope.reviewer');",
]) {
  test(`rejects classification presentation side effect: ${source}`, () => {
    assert.ok(checkSource('features/classification/components/bad.ts', source).length > 0);
  });
}
for (const [file, source] of [
  ['features/classification/state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/classification/state/bad.ts', "import { Router } from '@angular/router';"],
  [
    'features/classification/state/bad.ts',
    "import { ApiService } from '../../../core/api/api.service';",
  ],
  [
    'features/classification/state/bad.ts',
    "import { ReviewView } from '../components/review-view';",
  ],
  ['features/classification/state/bad.ts', "window.localStorage.setItem('reviewer', 'Alice');"],
  [
    'features/classification/pages/bad.ts',
    "import { ClassificationApi } from '../data-access/classification.api';",
  ],
  [
    'features/classification/data-access/bad.ts',
    "export { ReviewState } from '../state/review.state';",
  ],
  [
    'features/classification/state/bad.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/classification/components/bad.ts',
    "import type { Factor } from '../../factors/data-access/factor.models';",
  ],
  [
    'core/api/bad.ts',
    "export type { Run } from '../../features/classification/data-access/classification.models';",
  ],
  ['app.routes.ts', "const page = () => import('./pages/review');"],
  ['app.routes.ts', "const page = () => import('./pages/upload');"],
]) {
  test(`rejects classification reverse/removed owner: ${file}: ${source}`, () => {
    assert.ok(checkSource(file, source).length > 0);
  });
}
for (const [file, source] of [
  [
    'features/classification/components/good.ts',
    "import type { Run } from '../data-access/classification.models';",
  ],
  ['features/classification/components/good.ts', "import { RouterLink } from '@angular/router';"],
  [
    'features/classification/state/review.state.ts',
    "import { ClassificationApi } from '../data-access/classification.api';",
  ],
  [
    'features/classification/state/review.state.ts',
    "import { FactorsApi } from '../../factors/data-access/factor.api';",
  ],
  [
    'features/classification/state/upload.state.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/classification/pages/upload.ts',
    "import { InventoryUploadForm } from '../../inventories/components/upload-form';",
  ],
  [
    'features/classification/data-access/classification.models.ts',
    "export type { Factor } from '../../factors/data-access/factor.models';",
  ],
  [
    'features/classification/data-access/reviewer.storage.ts',
    "localStorage.getItem('openscope.reviewer');",
  ],
  ['app.routes.ts', "const page = () => import('./features/classification/pages/review');"],
]) {
  test(`allows classification native owner: ${file}: ${source}`, () => {
    assert.deepEqual(checkSource(file, source), []);
  });
}

// Step 14d: native planning owners; exact inventory composition only.
for (const [file, source] of [
  ['app.routes.ts', "const page=()=>import('./pages/pathways');"],
  ['app.routes.ts', "export {TargetsPanel} from './pages/targets-panel';"],
  ['features/planning/components/bad.ts', "import {HttpClient} from '@angular/common/http';"],
  ['features/planning/components/bad.ts', "import {inject as service} from '@angular/core';"],
  ['features/planning/components/bad.ts', "import {Router as Navigate} from '@angular/router';"],
  ['features/planning/components/bad.ts', "export {PlanningState} from '../state/planning.state';"],
  ['features/planning/components/bad.ts', "const api=()=>import('../data-access/planning.api');"],
  [
    'features/planning/components/bad.ts',
    "import {ThemeService} from '../../../core/theme/theme.service';",
  ],
  ['features/planning/components/bad.ts', "localStorage.getItem('openscope.scenario.7');"],
  ['features/planning/state/bad.ts', "import {HttpClient} from '@angular/common/http';"],
  ['features/planning/state/bad.ts', "import {Router} from '@angular/router';"],
  ['features/planning/state/bad.ts', "import {ApiService} from '../../../core/api/api.service';"],
  ['features/planning/state/bad.ts', "export {PathwaysView} from '../components/pathways-view';"],
  ['features/planning/state/bad.ts', "localStorage.setItem('openscope.scenario.7','{}');"],
  [
    'features/planning/state/bad.ts',
    "import {InventoryApi} from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/planning/state/bad.ts',
    "import {ReviewState} from '../../classification/state/review.state';",
  ],
  ['features/planning/pages/bad.ts', "import {PlanningApi} from '../data-access/planning.api';"],
  [
    'features/planning/data-access/bad.ts',
    "export {PlanningState} from '../state/planning.state';",
  ],
  [
    'core/api/bad.ts',
    "export type {Scenario} from '../../features/planning/data-access/planning.models';",
  ],
  [
    'shared/charts/bad.ts',
    "import type {Scenario} from '../../features/planning/data-access/planning.models';",
  ],
])
  test(`rejects planning ownership feedback: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
for (const [file, source] of [
  [
    'features/planning/components/good.ts',
    "import type {Scenario} from '../data-access/planning.models';",
  ],
  ['features/planning/components/good.ts', "import {RouterLink} from '@angular/router';"],
  [
    'features/planning/state/planning.state.ts',
    "import {InventoryApi} from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/planning/data-access/planning.models.ts',
    "export type {InventoryDetail} from '../../inventories/data-access/inventory.models';",
  ],
  [
    'features/planning/data-access/scenario.storage.ts',
    "localStorage.getItem('openscope.scenario.7');",
  ],
  ['app.routes.ts', "const page=()=>import('./features/planning/pages/pathways');"],
])
  test(`allows planning native owner: ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(file, source), []));

// Step 14e: actual aggregate deletion and native disclosure ownership.
for (const [file, source] of [
  ['app.routes.ts', "const page=()=>import('./pages/disclosure');"],
  ['pages/bad.ts', "import {ApiService} from '../core/api/api.service';"],
  ['core/api/bad.ts', "export type {DisclosureOut} from './contracts';"],
  ['features/disclosure/components/bad.ts', "import {HttpClient} from '@angular/common/http';"],
  ['features/disclosure/components/bad.ts', "import {inject as service} from '@angular/core';"],
  [
    'features/disclosure/components/bad.ts',
    "import {Router as Navigation} from '@angular/router';",
  ],
  [
    'features/disclosure/components/bad.ts',
    "import {DisclosureApi} from '../data-access/disclosure.api';",
  ],
  ['features/disclosure/components/bad.ts', "const state=()=>import('../state/disclosure.state');"],
  ['features/disclosure/components/bad.ts', "export {DisclosurePage} from '../pages/disclosure';"],
  [
    'features/disclosure/components/bad.ts',
    "import {AuthService} from '../../../core/auth/auth.service';",
  ],
  ['features/disclosure/components/bad.ts', "localStorage.getItem('draft');"],
  ['features/disclosure/state/bad.ts', "import {Router} from '@angular/router';"],
  ['features/disclosure/state/bad.ts', "import {HttpClient} from '@angular/common/http';"],
  ['features/disclosure/state/bad.ts', "import {ApiService} from '../../../core/api/api.service';"],
  ['features/disclosure/state/bad.ts', "localStorage.setItem('draft','x');"],
  [
    'features/disclosure/state/bad.ts',
    "export {DisclosureView} from '../components/disclosure-view';",
  ],
  [
    'features/disclosure/state/bad.ts',
    "import {InventoryApi} from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/disclosure/state/bad.ts',
    "import {PlanningApi} from '../../planning/data-access/planning.api';",
  ],
  [
    'features/disclosure/pages/bad.ts',
    "import {DisclosureApi} from '../data-access/disclosure.api';",
  ],
  [
    'features/disclosure/data-access/bad.ts',
    "export {DisclosureState} from '../state/disclosure.state';",
  ],
  [
    'core/api/bad.ts',
    "export type {DisclosureOut} from '../../features/disclosure/data-access/disclosure.models';",
  ],
  [
    'shared/ui/bad.ts',
    "import {DisclosureState} from '../../features/disclosure/state/disclosure.state';",
  ],
])
  test(`rejects disclosure removed/reverse owner: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
for (const [file, source] of [
  [
    'features/disclosure/components/good.ts',
    "import type {DisclosureOut} from '../data-access/disclosure.models';",
  ],
  ['features/disclosure/components/good.ts', "import {RouterLink} from '@angular/router';"],
  [
    'features/disclosure/state/disclosure.state.ts',
    "import {InventoryApi} from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/disclosure/data-access/disclosure.models.ts',
    "export type {InventorySummary} from '../../inventories/data-access/inventory.models';",
  ],
  ['core/api/runtime.api.ts', "import type {Meta} from './runtime.models';"],
  ['app.routes.ts', "const page=()=>import('./features/disclosure/pages/disclosure');"],
])
  test(`allows disclosure native owner: ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(file, source), []));

for (const [file, source] of [
  ['app.routes.ts', "const page=()=>import('./pages/pcaf');"],
  ['features/pcaf/components/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/pcaf/components/bad.ts', "import { PcafApi } from '../data-access/pcaf.api';"],
  ['features/pcaf/components/bad.ts', "import { PcafState } from '../state/pcaf.state';"],
  ['features/pcaf/components/bad.ts', "import { PcafPage } from '../pages/pcaf';"],
  ['features/pcaf/components/bad.ts', "import { inject as service } from '@angular/core';"],
  [
    'features/pcaf/components/bad.ts',
    "import { AuthService } from '../../../core/auth/auth.service';",
  ],
  ['features/pcaf/components/bad.ts', "import { Router as Navigation } from '@angular/router';"],
  ['features/pcaf/components/bad.ts', "const data=localStorage.getItem('portfolio');"],
  ['features/pcaf/state/bad.ts', "const data=localStorage.getItem('portfolio');"],
  ['features/pcaf/state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/pcaf/state/bad.ts', "import { Router } from '@angular/router';"],
  ['features/pcaf/state/bad.ts', "import { PcafView } from '../components/pcaf-view';"],
  ['features/pcaf/state/bad.ts', "import { PcafPage } from '../pages/pcaf';"],
  [
    'features/pcaf/state/bad.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  ['features/pcaf/pages/bad.ts', "import { PcafApi } from '../data-access/pcaf.api';"],
  ['features/pcaf/pages/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/pcaf/data-access/bad.ts', "export { PcafState } from '../state/pcaf.state';"],
  ['features/pcaf/data-access/bad.ts', "export { PcafView } from '../components/pcaf-view';"],
  ['features/pcaf/data-access/bad.ts', "const page=()=>import('../pages/pcaf');"],
  ['core/api/bad.ts', "import { PcafApi } from '../../features/pcaf/data-access/pcaf.api';"],
  ['shared/ui/bad.ts', "import { PcafState } from '../../features/pcaf/state/pcaf.state';"],
])
  test(`PCAF rejects wrong owner: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
for (const [file, source] of [
  [
    'features/pcaf/components/good.ts',
    "import type { Result, Portfolio } from '../data-access/pcaf.models';",
  ],
  ['features/pcaf/components/good.ts', "import { Component,input,output } from '@angular/core';"],
  ['features/pcaf/state/good.ts', "import { PcafApi } from '../data-access/pcaf.api';"],
  [
    'features/pcaf/pages/good.ts',
    "import { PcafState } from '../state/pcaf.state';import { PcafView } from '../components/pcaf-view';",
  ],
  ['features/pcaf/data-access/good.ts', "import { HttpClient } from '@angular/common/http';"],
  ['app.routes.ts', "const page=()=>import('./features/pcaf/pages/pcaf');"],
])
  test(`PCAF permits native owner: ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(file, source), []));

for (const [file, source] of [
  ['features/pcaf/state/bad.ts', "document.createElement('a');"],
  ['features/pcaf/state/bad.ts', 'URL.createObjectURL(blob);'],
  ['features/pcaf/state/bad.ts', "const blob=new Blob(['raw']);"],
  ['features/pcaf/components/bad.ts', "document.createElement('a');"],
])
  test(`PCAF rejects browser effects in orchestration/presentation: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
test('PCAF permits concrete download adapter effects', () =>
  assert.deepEqual(
    checkSource(
      'features/pcaf/data-access/pcaf.download.ts',
      "const link=document.createElement('a');const url=URL.createObjectURL(new Blob(['raw']));",
    ),
    [],
  ));

for (const [file, source] of [
  ['app.routes.ts', "const p=()=>import('./pages/suppliers');"],
  ['app.routes.ts', "export { SupplierPortalPage } from './pages/supplier-portal';"],
  ['features/suppliers/components/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  [
    'features/suppliers/components/bad.ts',
    "import { SuppliersApi } from '../data-access/suppliers.api';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import { SupplierPortalApi } from '../data-access/supplier-portal.api';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import { SupplierPortalState } from '../state/supplier-portal.state';",
  ],
  ['features/suppliers/components/bad.ts', "import { SuppliersPage } from '../pages/suppliers';"],
  ['features/suppliers/components/bad.ts', "import { inject as service } from '@angular/core';"],
  [
    'features/suppliers/components/bad.ts',
    "import { SupplierBrowser } from '../data-access/supplier.browser';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import { AuthService } from '../../../core/auth/auth.service';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import { Router as Navigation } from '@angular/router';",
  ],
  ['features/suppliers/state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/suppliers/state/bad.ts', "import { Router } from '@angular/router';"],
  [
    'features/suppliers/state/bad.ts',
    "import { SuppliersView } from '../components/suppliers-view';",
  ],
  ['features/suppliers/state/bad.ts', "import { SuppliersPage } from '../pages/suppliers';"],
  [
    'features/suppliers/state/bad.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/suppliers/components/bad.ts',
    "import type { InventorySummary } from '../../inventories/data-access/inventory.models';",
  ],
  [
    'features/suppliers/pages/bad.ts',
    "import { SuppliersApi } from '../data-access/suppliers.api';",
  ],
  ['features/suppliers/pages/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  [
    'features/suppliers/data-access/bad.ts',
    "export { SuppliersState } from '../state/suppliers.state';",
  ],
  [
    'features/suppliers/data-access/bad.ts',
    "export { SuppliersView } from '../components/suppliers-view';",
  ],
  ['features/suppliers/data-access/bad.ts', "const p=()=>import('../pages/suppliers');"],
  [
    'features/suppliers/data-access/supplier-portal.api.ts',
    "import { SupplierPortalCapability } from './supplier-portal.capability';",
  ],
  [
    'core/api/bad.ts',
    "import { SuppliersApi } from '../../features/suppliers/data-access/suppliers.api';",
  ],
  [
    'shared/ui/bad.ts',
    "import { SupplierPortalState } from '../../features/suppliers/state/supplier-portal.state';",
  ],
])
  test(`suppliers reject wrong owner: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
for (const source of [
  "document.createElement('a');",
  'URL.createObjectURL(blob);',
  "new Blob(['raw']);",
  'location.hash;',
  "localStorage.setItem('token','raw');",
  "sessionStorage.setItem('token','raw');",
  'new FormData();',
  "new URLSearchParams('raw');",
  "history.replaceState(null,'','/');",
])
  for (const folder of ['components', 'state'])
    test(`suppliers reject browser/transport effects in ${folder}: ${source}`, () =>
      assert.ok(checkSource(`features/suppliers/${folder}/bad.ts`, source).length > 0));
for (const [file, source] of [
  [
    'features/suppliers/components/good.ts',
    "import type { SupplierRequest } from '../data-access/suppliers.models';",
  ],
  [
    'features/suppliers/components/good.ts',
    "import type { Portal } from '../data-access/supplier-portal.models';",
  ],
  [
    'features/suppliers/components/good.ts',
    "import { Component,input,output } from '@angular/core';",
  ],
  [
    'features/suppliers/components/good.ts',
    "import { eventChecked } from '../../../shared/ui/form-events';",
  ],
  [
    'features/suppliers/state/good.ts',
    "import { SuppliersApi } from '../data-access/suppliers.api';",
  ],
  [
    'features/suppliers/state/suppliers.state.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/suppliers/data-access/suppliers.models.ts',
    "import type { InventorySummary } from '../../inventories/data-access/inventory.models';",
  ],
  [
    'features/suppliers/pages/good.ts',
    "import { SupplierPortalState } from '../state/supplier-portal.state';import { SupplierPortalView } from '../components/supplier-portal-view';import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';",
  ],
  ['features/suppliers/data-access/good.ts', "import { HttpClient } from '@angular/common/http';"],
  [
    'features/suppliers/data-access/supplier.browser.ts',
    "document.createElement('a');URL.createObjectURL(blob);location.origin;",
  ],
  [
    'features/suppliers/data-access/supplier-portal.capability.ts',
    "new URLSearchParams(location.hash);history.replaceState(null,'','/');",
  ],
  ['app.routes.ts', "const p=()=>import('./features/suppliers/pages/supplier-portal');"],
])
  test(`suppliers permit native owner: ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(file, source), []));

for (const [file, source] of [
  ['app.routes.ts', "const p=()=>import('./pages/tagging');"],
  ['features/tagging/pages/bad.ts', "export { TaggingPage } from '../../../pages/tagging';"],
  ['features/tagging/components/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  [
    'features/tagging/components/bad.ts',
    "import { TaggingApi } from '../data-access/tagging.api';",
  ],
  [
    'features/tagging/components/bad.ts',
    "import { TaggingDownload } from '../data-access/tagging.download';",
  ],
  ['features/tagging/components/bad.ts', "import { TaggingState } from '../state/tagging.state';"],
  ['features/tagging/components/bad.ts', "import { TaggingPage } from '../pages/tagging';"],
  ['features/tagging/components/bad.ts', "import { inject as service } from '@angular/core';"],
  [
    'features/tagging/components/bad.ts',
    "import { AuthService } from '../../../core/auth/auth.service';",
  ],
  ['features/tagging/components/bad.ts', "import { Router as Navigation } from '@angular/router';"],
  ['features/tagging/state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/tagging/state/bad.ts', "import { Router } from '@angular/router';"],
  ['features/tagging/state/bad.ts', "import { TaggingView } from '../components/tagging-view';"],
  ['features/tagging/state/bad.ts', "import { TaggingPage } from '../pages/tagging';"],
  [
    'features/tagging/state/bad.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/tagging/components/bad.ts',
    "import type { InventorySummary } from '../../inventories/data-access/inventory.models';",
  ],
  ['features/tagging/pages/bad.ts', "import { TaggingApi } from '../data-access/tagging.api';"],
  ['features/tagging/pages/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['features/tagging/data-access/bad.ts', "export { TaggingState } from '../state/tagging.state';"],
  [
    'features/tagging/data-access/bad.ts',
    "export { TaggingView } from '../components/tagging-view';",
  ],
  ['features/tagging/data-access/bad.ts', "const p=()=>import('../pages/tagging');"],
  [
    'core/api/bad.ts',
    "import { TaggingApi } from '../../features/tagging/data-access/tagging.api';",
  ],
  [
    'shared/ui/bad.ts',
    "import { TaggingState } from '../../features/tagging/state/tagging.state';",
  ],
])
  test(`tagging rejects wrong owner: ${file}: ${source}`, () =>
    assert.ok(checkSource(file, source).length > 0));
for (const source of [
  "document.createElement('a');",
  'URL.createObjectURL(blob);',
  'location.href;',
  "localStorage.getItem('tagging');",
  "sessionStorage.getItem('tagging');",
  'new FormData();',
  "new Blob(['raw']);",
])
  for (const folder of ['components', 'state'])
    test(`tagging rejects browser effects in ${folder}: ${source}`, () =>
      assert.ok(checkSource(`features/tagging/${folder}/bad.ts`, source).length > 0));
for (const [file, source] of [
  [
    'features/tagging/components/good.ts',
    "import type { Tagging,Validation,InventorySummary } from '../data-access/tagging.models';",
  ],
  [
    'features/tagging/components/good.ts',
    "import { Component,input,output } from '@angular/core';",
  ],
  ['features/tagging/state/good.ts', "import { TaggingApi } from '../data-access/tagging.api';"],
  [
    'features/tagging/state/good.ts',
    'if(error.error instanceof Blob){const text=await error.error.text();}',
  ],
  [
    'features/tagging/state/tagging.state.ts',
    "import { InventoryApi } from '../../inventories/data-access/inventory.api';",
  ],
  [
    'features/tagging/data-access/tagging.models.ts',
    "export type { InventorySummary } from '../../inventories/data-access/inventory.models';",
  ],
  [
    'features/tagging/pages/good.ts',
    "import { TaggingState } from '../state/tagging.state';import { TaggingView } from '../components/tagging-view';",
  ],
  [
    'features/tagging/data-access/tagging.api.ts',
    "import { HttpClient } from '@angular/common/http';",
  ],
  [
    'features/tagging/data-access/tagging.download.ts',
    "const a=document.createElement('a');const url=URL.createObjectURL(blob);",
  ],
  ['app.routes.ts', "const p=()=>import('./features/tagging/pages/tagging');"],
])
  test(`tagging permits native owner: ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(file, source), []));

for (const name of ['account', 'security', 'recover']) {
  test(`workspace rejects exhausted ${name} route import`, () =>
    assert.ok(checkSource('app.routes.ts', `const page=()=>import('./pages/${name}');`).length));
  for (const folder of ['components', 'state', 'data-access'])
    test(`workspace rejects ${name} root forwarding from ${folder}`, () =>
      assert.ok(
        checkSource(
          `features/workspace/${folder}/bad.ts`,
          `export { Page } from '../../../pages/${name}';`,
        ).length,
      ));
  test(`workspace permits native ${name} lazy route`, () =>
    assert.deepEqual(
      checkSource('app.routes.ts', `const page=()=>import('./features/workspace/pages/${name}');`),
      [],
    ));
}
for (const [file, source] of [
  ['components/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['components/bad.ts', "import { inject as service } from '@angular/core';"],
  ['components/bad.ts', "import { AuthService } from '../../../core/auth/auth.service';"],
  ['components/bad.ts', "import { AccountState } from '../state/account.state';"],
  ['components/bad.ts', "import { AccountApi } from '../data-access/account.api';"],
  ['components/bad.ts', "import { RecoveryCapability } from '../data-access/recovery.capability';"],
  ['components/bad.ts', "import { Router as Navigation } from '@angular/router';"],
  ['state/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['state/bad.ts', "import { Router } from '@angular/router';"],
  ['state/bad.ts', "import { AccountView } from '../components/account-view';"],
  ['state/bad.ts', "import { AccountPage } from '../pages/account';"],
  ['state/bad.ts', "import { InventoryApi } from '../../inventories/data-access/inventory.api';"],
  ['state/bad.ts', "import { AuthService } from '../../../core/auth/auth.service';"],
  ['pages/bad.ts', "import { AccountApi } from '../data-access/account.api';"],
  ['pages/bad.ts', "import { HttpClient } from '@angular/common/http';"],
  ['data-access/account.api.ts', "import { AuthService } from '../../../core/auth/auth.service';"],
  ['data-access/recovery.api.ts', "import { RecoveryCapability } from './recovery.capability';"],
  ['data-access/bad.ts', "import { AccountState } from '../state/account.state';"],
  ['data-access/bad.ts', "export { RecoverView } from '../components/recover-view';"],
  ['data-access/bad.ts', "const page=()=>import('../pages/account');"],
])
  test(`workspace rejects wrong owner ${file}: ${source}`, () =>
    assert.ok(checkSource(`features/workspace/${file}`, source).length));
for (const source of [
  'location.hash;',
  "history.replaceState(null,'','/recover');",
  'new URLSearchParams(location.hash);',
  "localStorage.getItem('capability');",
  "sessionStorage.getItem('capability');",
  "document.createElement('a');",
])
  for (const folder of ['components', 'state'])
    test(`workspace rejects ${folder} browser effect ${source}`, () =>
      assert.ok(checkSource(`features/workspace/${folder}/bad.ts`, source).length));
for (const [file, source] of [
  [
    'core/auth/bad.ts',
    "import { AccountState } from '../../features/workspace/state/account.state';",
  ],
  [
    'shared/ui/bad.ts',
    "import { AccountApi } from '../../features/workspace/data-access/account.api';",
  ],
])
  test(`workspace rejects inward shared/session dependency: ${file}`, () =>
    assert.ok(checkSource(file, source).length));
for (const [file, source] of [
  [
    'components/good.ts',
    "import type { WorkspaceUser,SessionInfo,InvitationDraft } from '../data-access/workspace.models';",
  ],
  [
    'components/good.ts',
    "import { Component,input,output } from '@angular/core';import { RouterLink } from '@angular/router';",
  ],
  [
    'state/account.state.ts',
    "import { AuthService } from '../../../core/auth/auth.service';import { AccountApi } from '../data-access/account.api';",
  ],
  [
    'state/security.state.ts',
    "import { AuthService } from '../../../core/auth/auth.service';import { SecurityApi } from '../data-access/security.api';",
  ],
  [
    'state/recover.state.ts',
    "import { RecoveryCapability } from '../data-access/recovery.capability';import { RecoveryApi } from '../data-access/recovery.api';",
  ],
  [
    'state/account.state.ts',
    "import { WORKSPACE_NAVIGATION } from '../data-access/workspace.navigation';",
  ],
  [
    'pages/workspace-navigation.ts',
    "import { Router } from '@angular/router';import { WORKSPACE_NAVIGATION } from '../data-access/workspace.navigation';",
  ],
  [
    'pages/recover.ts',
    "import { RecoveryCapability } from '../data-access/recovery.capability';import { RecoverState } from '../state/recover.state';",
  ],
  [
    'data-access/recovery.capability.ts',
    "const params=new URLSearchParams(location.hash.slice(1));history.replaceState(null,'',location.pathname);",
  ],
  ['data-access/account.api.ts', "import { HttpClient } from '@angular/common/http';"],
])
  test(`workspace permits explicit native owner ${file}: ${source}`, () =>
    assert.deepEqual(checkSource(`features/workspace/${file}`, source), []));
