import { Routes } from '@angular/router';
import { workspaceGuard } from './core/auth/workspace.guard';

const pages: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'overview' },
  {
    path: 'overview',
    title: 'Overview · openscope',
    loadComponent: () =>
      import('./features/inventories/pages/overview').then((m) => m.OverviewPage),
  },
  {
    path: 'overview/:id',
    title: 'Inventory · openscope',
    loadComponent: () =>
      import('./features/inventories/pages/overview').then((m) => m.OverviewPage),
  },
  {
    path: 'overview/:id/lines',
    title: 'Line explorer · openscope',
    loadComponent: () => import('./features/inventories/pages/lines').then((m) => m.LinesPage),
  },
  {
    path: 'review',
    title: 'Scope 3 review · openscope',
    loadComponent: () => import('./features/classification/pages/review').then((m) => m.ReviewPage),
  },
  {
    path: 'review/:runId',
    title: 'Scope 3 review · openscope',
    loadComponent: () => import('./features/classification/pages/review').then((m) => m.ReviewPage),
  },
  {
    path: 'pathways',
    title: 'Pathways · openscope',
    loadComponent: () => import('./features/planning/pages/pathways').then((m) => m.PathwaysPage),
  },
  {
    path: 'pathways/:id',
    title: 'Pathways · openscope',
    loadComponent: () => import('./features/planning/pages/pathways').then((m) => m.PathwaysPage),
  },
  {
    path: 'disclosure',
    title: 'Disclosure · openscope',
    loadComponent: () =>
      import('./features/disclosure/pages/disclosure').then((m) => m.DisclosurePage),
  },
  {
    path: 'disclosure/:id',
    title: 'Disclosure · openscope',
    loadComponent: () =>
      import('./features/disclosure/pages/disclosure').then((m) => m.DisclosurePage),
  },
  {
    path: 'factors',
    title: 'Emission factors · openscope',
    loadComponent: () => import('./features/factors/pages/factors').then((m) => m.FactorsPage),
  },
  {
    path: 'upload',
    title: 'Upload · openscope',
    loadComponent: () => import('./features/classification/pages/upload').then((m) => m.UploadPage),
  },
  {
    path: 'pcaf',
    title: 'Financed emissions · openscope',
    loadComponent: () => import('./features/pcaf/pages/pcaf').then((m) => m.PcafPage),
  },
  {
    path: 'suppliers',
    title: 'Suppliers · openscope',
    loadComponent: () =>
      import('./features/suppliers/pages/suppliers').then((m) => m.SuppliersPage),
  },
  {
    path: 'tagging',
    title: 'XBRL tagging · openscope',
    loadComponent: () => import('./features/tagging/pages/tagging').then((m) => m.TaggingPage),
  },
  {
    path: 'supplier-portal',
    title: 'Supplier portal · openscope',
    loadComponent: () =>
      import('./features/suppliers/pages/supplier-portal').then((m) => m.SupplierPortalPage),
  },
  {
    path: 'account',
    title: 'Workspace · openscope',
    loadComponent: () => import('./features/workspace/pages/account').then((m) => m.AccountPage),
  },
  {
    path: 'security',
    title: 'Account security · openscope',
    loadComponent: () => import('./features/workspace/pages/security').then((m) => m.SecurityPage),
  },
  {
    path: 'recover',
    title: 'Account recovery · openscope',
    loadComponent: () => import('./features/workspace/pages/recover').then((m) => m.RecoverPage),
  },
  { path: '**', redirectTo: 'overview' },
];

export const routes: Routes = pages.map((route) =>
  ['account', 'recover', 'supplier-portal', '**', ''].includes(route.path ?? '')
    ? route
    : { ...route, canActivate: [workspaceGuard] },
);
