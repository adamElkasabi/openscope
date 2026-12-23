import js from '@eslint/js';
import tseslint from 'typescript-eslint';

// Expand semantic coverage feature by feature; unmigrated pages are not called lint-clean.
const migrated = [
  'src/app/core/**/*.ts',
  'src/app/shared/**/*.ts',
  'src/app/features/inventories/**/*.ts',
  'src/app/features/factors/**/*.ts',
  'src/app/features/classification/**/*.ts',
  'src/app/features/planning/**/*.ts',
  'src/app/features/disclosure/**/*.ts',
  'src/app/features/pcaf/**/*.ts',
  'src/app/features/suppliers/**/*.ts',
  'src/app/features/tagging/**/*.ts',
  'src/app/features/workspace/**/*.ts',
];
export default tseslint.config(
  { ignores: ['src/app/core/api/generated/**', 'dist/**', '.angular/**', 'node_modules/**'] },
  { ...js.configs.recommended, files: migrated },
  ...tseslint.configs.recommended.map((config) => ({ ...config, files: migrated })),
  { files: migrated, rules: { '@typescript-eslint/consistent-type-imports': 'error' } },
);
