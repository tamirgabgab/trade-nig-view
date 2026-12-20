import js from '@eslint/js';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';
import globals from 'globals';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  {
    ignores: [
      'dist',
      'dist-new',
      'dist-old',
      'coverage',
      'node_modules',
      'playwright-report',
      'test-results',
      'src/api/schema.ts',
    ],
  },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [js.configs.recommended, ...tseslint.configs.strictTypeChecked],
    languageOptions: {
      ecmaVersion: 2023,
      globals: globals.browser,
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
    plugins: { 'react-hooks': reactHooks, 'react-refresh': reactRefresh },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': ['warn', { allowConstantExport: true }],
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/restrict-template-expressions': ['error', { allowNumber: true }],
      // UX4 (ADR 0105): every displayed number goes through format(value, kind) only.
      'no-restricted-syntax': [
        'error',
        {
          selector: 'CallExpression[callee.property.name=/^(toFixed|toPrecision)$/]',
          message:
            'Display numbers with format(value, kind) from components/formatNumber.ts (ADR 0105).',
        },
        {
          selector:
            "CallExpression[callee.property.name='toLocaleString'], NewExpression[callee.object.name='Intl'][callee.property.name='NumberFormat']",
          message:
            'Display numbers with format(value, kind) and dates with formatDay/formatClock (ADR 0105).',
        },
        {
          selector: 'Property[key.name=/^(minimum|maximum)(Fraction|Significant)Digits$/]',
          message:
            "Digits are set in formatNumber.ts's DIGITS table only: use format(value, kind) (ADR 0105).",
        },
      ],
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['lightweight-charts'],
              message: 'Only src/chart/ may import lightweight-charts (use ChartEngine).',
            },
          ],
        },
      ],
    },
  },
  {
    files: ['src/chart/**/*.{ts,tsx}'],
    rules: { 'no-restricted-imports': 'off' },
  },
  {
    // The formatter itself, and tests that check what it writes.
    files: ['src/components/formatNumber.ts', '**/*.test.{ts,tsx}', 'e2e/**/*.ts'],
    rules: { 'no-restricted-syntax': 'off' },
  },
);
