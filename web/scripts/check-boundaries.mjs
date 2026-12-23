import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const legacy = [
  'api/api.service',
  'api/schema',
  'core/auth.service',
  'core/theme.service',
  'core/format',
  'charts/options',
  'shared/ui',
  'pages/overview',
  'pages/lines',
  'pages/factors',
  'pages/review',
  'pages/upload',
  'pages/pathways',
  'pages/targets-panel',
  'pages/disclosure',
  'pages/pcaf',
  'pages/suppliers',
  'pages/supplier-portal',
  'pages/tagging',
  'pages/account',
  'pages/security',
  'pages/recover',
  'core/api/api.service',
  'core/api/contracts',
];

/** Check actual import/export/dynamic-import nodes, not documentation substrings. */
export function checkSource(file, source) {
  const problems = [];
  const tree = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true);
  const production = !file.endsWith('.spec.ts');
  const feature = file.match(
    /^features\/(inventories|factors|classification|planning|disclosure|pcaf|suppliers|tagging|workspace)\//,
  )?.[1];
  const component =
    /^features\/(inventories|factors|classification|planning|disclosure|pcaf|suppliers|tagging|workspace)\/components\//.test(
      file,
    );
  const state =
    /^features\/(inventories|factors|classification|planning|disclosure|pcaf|suppliers|tagging|workspace)\/state\//.test(
      file,
    );
  const route =
    /^features\/(inventories|factors|classification|planning|disclosure|pcaf|suppliers|tagging|workspace)\/pages\//.test(
      file,
    );
  function check(specifier, names = []) {
    const target = specifier.startsWith('.')
      ? path.posix.normalize(path.posix.join(path.posix.dirname(file), specifier))
      : specifier;
    const reject = (reason) => problems.push(`${file}: ${specifier}: ${reason}`);
    if (legacy.includes(target)) reject('removed owner path');
    if (!production) return;
    if (file.startsWith('core/') && /^(features|pages)\//.test(target))
      reject('core must not depend on features/pages');
    if (file.startsWith('shared/') && /^(core|features|pages)\//.test(target))
      reject('shared must not depend on application/feature state');
    if (
      component &&
      /\/(data-access|state|pages)\//.test(target) &&
      !(
        feature === 'suppliers' &&
        [
          'features/suppliers/data-access/suppliers.models',
          'features/suppliers/data-access/supplier-portal.models',
        ].includes(target)
      ) &&
      target !==
        `features/${feature}/data-access/${feature === 'inventories' ? 'inventory' : feature === 'factors' ? 'factor' : feature === 'planning' ? 'planning' : feature === 'disclosure' ? 'disclosure' : feature === 'pcaf' ? 'pcaf' : feature === 'tagging' ? 'tagging' : feature === 'workspace' ? 'workspace' : 'classification'}.models`
    )
      reject('presentation cannot consume transport/state/routes');
    if (component && target.startsWith('core/'))
      reject('presentation receives core values as inputs');
    if ((component || state || route) && target === '@angular/common/http')
      reject('HTTP belongs in data-access');
    if ((component || state) && target === '@angular/router' && names.includes('Router'))
      reject('navigation belongs in the route container');
    if (state && (/\/(components|pages)\//.test(target) || target.startsWith('shared/ui/')))
      reject('state cannot consume UI/routes');
    if (route && /\/data-access\/[^/]+\.api$/.test(target))
      reject('route binds state, not HTTP transport');
    if (
      /^features\/(inventories|factors|classification|planning|disclosure|pcaf|suppliers|tagging|workspace)\/data-access\//.test(
        file,
      ) &&
      /\/(state|components|pages)\//.test(target)
    )
      reject('transport cannot depend on state/UI/routes');
    if (
      /^features\/factors\//.test(file) &&
      /^features\//.test(target) &&
      !target.startsWith('features/factors/')
    )
      reject('factors must not depend on another feature');
    if (
      ['factors', 'classification', 'planning'].includes(feature) &&
      target === 'core/api/api.service'
    )
      reject('migrated features must use native transport, not the transitional aggregate');
    if (
      feature === 'classification' &&
      target.startsWith('features/') &&
      !target.startsWith('features/classification/')
    ) {
      const composition = {
        'features/classification/state/review.state.ts': [
          'features/factors/data-access/factor.api',
        ],
        'features/classification/state/upload.state.ts': [
          'features/inventories/data-access/inventory.api',
        ],
        'features/classification/pages/upload.ts': ['features/inventories/components/upload-form'],
        'features/classification/data-access/classification.models.ts': [
          'features/factors/data-access/factor.models',
          'features/inventories/data-access/inventory.models',
        ],
      };
      if (!(composition[file] ?? []).includes(target))
        reject('classification cross-feature composition must use the explicit native owner');
    }
    if (
      [
        'classification',
        'planning',
        'disclosure',
        'pcaf',
        'suppliers',
        'tagging',
        'workspace',
      ].includes(feature) &&
      component &&
      target === '@angular/core' &&
      names.includes('inject')
    )
      reject('feature presentation receives data/intent bindings, not injected services');
    if (
      feature === 'planning' &&
      target.startsWith('features/') &&
      !target.startsWith('features/planning/')
    ) {
      const composition = {
        'features/planning/state/planning.state.ts': [
          'features/inventories/data-access/inventory.api',
        ],
        'features/planning/data-access/planning.models.ts': [
          'features/inventories/data-access/inventory.models',
        ],
      };
      if (!(composition[file] ?? []).includes(target))
        reject('planning cross-feature composition must use the explicit native owner');
    }
    if (
      feature === 'disclosure' &&
      target.startsWith('features/') &&
      !target.startsWith('features/disclosure/')
    ) {
      const composition = {
        'features/disclosure/state/disclosure.state.ts': [
          'features/inventories/data-access/inventory.api',
        ],
        'features/disclosure/data-access/disclosure.models.ts': [
          'features/inventories/data-access/inventory.models',
        ],
      };
      if (!(composition[file] ?? []).includes(target))
        reject('disclosure cross-feature composition must use the explicit native owner');
    }
    if (
      feature === 'pcaf' &&
      target.startsWith('features/') &&
      !target.startsWith('features/pcaf/')
    )
      reject('PCAF must not depend on another feature');
    if (
      feature === 'suppliers' &&
      target.startsWith('features/') &&
      !target.startsWith('features/suppliers/') &&
      !(
        (file === 'features/suppliers/state/suppliers.state.ts' &&
          target === 'features/inventories/data-access/inventory.api') ||
        (file === 'features/suppliers/data-access/suppliers.models.ts' &&
          target === 'features/inventories/data-access/inventory.models')
      )
    )
      reject('supplier cross-feature composition must use the explicit inventory owner');
    if (
      file === 'features/suppliers/data-access/supplier-portal.api.ts' &&
      target.endsWith('supplier-portal.capability')
    )
      reject('root portal transport receives a token per call, not route capability state');
    if (
      feature === 'tagging' &&
      target.startsWith('features/') &&
      !target.startsWith('features/tagging/') &&
      !(
        (file === 'features/tagging/state/tagging.state.ts' &&
          target === 'features/inventories/data-access/inventory.api') ||
        (file === 'features/tagging/data-access/tagging.models.ts' &&
          target === 'features/inventories/data-access/inventory.models')
      )
    )
      reject('tagging cross-feature composition must use the explicit inventory owner');
    if (
      feature === 'workspace' &&
      target.startsWith('features/') &&
      !target.startsWith('features/workspace/')
    )
      reject('workspace cannot depend on unrelated feature owners');
    if (
      feature === 'workspace' &&
      target === 'core/auth/auth.service' &&
      ![
        'features/workspace/state/account.state.ts',
        'features/workspace/state/security.state.ts',
      ].includes(file)
    )
      reject('shared session auth is composed explicitly by account/security state only');
    if (
      feature === 'workspace' &&
      target.endsWith('/recovery.capability') &&
      ![
        'features/workspace/state/recover.state.ts',
        'features/workspace/pages/recover.ts',
      ].includes(file)
    )
      reject('recovery capture is route-local, never cached in root HTTP transport');
    if (file.startsWith('shared/charts/') && target.startsWith('@angular/'))
      reject('chart option builders and tokens stay framework-free');
  }
  function visit(node) {
    if (
      production &&
      [
        'classification',
        'planning',
        'disclosure',
        'pcaf',
        'suppliers',
        'tagging',
        'workspace',
      ].includes(feature) &&
      (component || state) &&
      ts.isIdentifier(node) &&
      node.text === 'localStorage'
    )
      problems.push(`${file}: browser storage belongs in data-access, not UI/state`);

    if (
      production &&
      ['pcaf', 'suppliers'].includes(feature) &&
      (component || state) &&
      ts.isIdentifier(node) &&
      ['document', 'URL', 'Blob'].includes(node.text)
    )
      problems.push(`${file}: concrete browser download effects belong in data-access`);

    if (
      production &&
      feature === 'suppliers' &&
      (component || state) &&
      ts.isIdentifier(node) &&
      ['location', 'sessionStorage', 'FormData', 'URLSearchParams'].includes(node.text)
    )
      problems.push(`${file}: supplier browser/transport effects belong in data-access`);
    if (
      production &&
      feature === 'suppliers' &&
      (component || state) &&
      ts.isIdentifier(node) &&
      node.text === 'history' &&
      ts.isPropertyAccessExpression(node.parent) &&
      node.parent.expression === node
    )
      problems.push(`${file}: browser history belongs in the route-scoped capability adapter`);
    if (
      production &&
      feature === 'tagging' &&
      (component || state) &&
      ts.isIdentifier(node) &&
      ['document', 'URL', 'location', 'sessionStorage', 'FormData'].includes(node.text)
    )
      problems.push(`${file}: tagging browser download effects belong in data-access`);
    if (
      production &&
      feature === 'tagging' &&
      (component || state) &&
      ts.isNewExpression(node) &&
      ts.isIdentifier(node.expression) &&
      node.expression.text === 'Blob'
    )
      problems.push(
        `${file}: constructing download blobs belongs in data-access; native instanceof Blob error handling is retained`,
      );
    if (
      production &&
      feature === 'workspace' &&
      (component || state) &&
      ts.isIdentifier(node) &&
      ['document', 'URL', 'location', 'sessionStorage', 'FormData', 'URLSearchParams'].includes(
        node.text,
      )
    )
      problems.push(`${file}: workspace browser effects belong in the route capability adapter`);
    if (
      production &&
      feature === 'workspace' &&
      (component || state) &&
      ts.isIdentifier(node) &&
      node.text === 'history' &&
      ts.isPropertyAccessExpression(node.parent) &&
      node.parent.expression === node
    )
      problems.push(`${file}: workspace history belongs in the route capability adapter`);
    if (
      (ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) &&
      node.moduleSpecifier &&
      ts.isStringLiteral(node.moduleSpecifier)
    ) {
      const bindings = ts.isImportDeclaration(node) ? node.importClause?.namedBindings : undefined;
      const names =
        bindings && ts.isNamedImports(bindings)
          ? bindings.elements.map((n) => (n.propertyName ?? n.name).text)
          : [];
      check(node.moduleSpecifier.text, names);
    }
    if (
      ts.isCallExpression(node) &&
      node.expression.kind === ts.SyntaxKind.ImportKeyword &&
      node.arguments[0] &&
      ts.isStringLiteral(node.arguments[0])
    )
      check(node.arguments[0].text);
    ts.forEachChild(node, visit);
  }
  visit(tree);
  return problems;
}

export function checkTree(root) {
  const problems = [];
  function walk(directory) {
    for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
      const full = path.join(directory, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith('.ts') && !full.includes(`${path.sep}generated${path.sep}`))
        problems.push(
          ...checkSource(
            path.relative(root, full).split(path.sep).join('/'),
            fs.readFileSync(full, 'utf8'),
          ),
        );
    }
  }
  walk(root);
  for (const owner of legacy) {
    if (
      fs.existsSync(path.join(root, `${owner}.ts`)) ||
      fs.existsSync(path.join(root, `${owner}.d.ts`))
    )
      problems.push(`${owner}: removed file still exists`);
  }
  return problems;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const root = fileURLToPath(new URL('../src/app/', import.meta.url));
  const problems = checkTree(root);
  if (problems.length) {
    console.error(problems.join('\n'));
    process.exitCode = 1;
  } else
    console.log('Frontend owner/import boundaries passed across the complete application tree.');
}
