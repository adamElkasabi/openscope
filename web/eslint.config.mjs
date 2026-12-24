import js from '@eslint/js';
import tseslint from 'typescript-eslint';

// Every feature now has a native owner; lint future features at the same boundary.
const ownedSources = ['src/app/core/**/*.ts', 'src/app/shared/**/*.ts', 'src/app/features/**/*.ts'];
export default tseslint.config(
  { ignores: ['src/app/core/api/generated/**', 'dist/**', '.angular/**', 'node_modules/**'] },
  { ...js.configs.recommended, files: ownedSources },
  ...tseslint.configs.recommended.map((config) => ({ ...config, files: ownedSources })),
  { files: ownedSources, rules: { '@typescript-eslint/consistent-type-imports': 'error' } },
);
