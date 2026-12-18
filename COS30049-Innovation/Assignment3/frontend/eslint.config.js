/**
 * ESLint configuration (flat config).
 *
 * Why these rules: the project only needs the standard JavaScript rules plus the
 * React Hooks rules, which catch the most common React bugs (hooks called
 * conditionally, missing effect dependencies). Everything is reported as an
 * error or warning and `npm run lint` fails on warnings too (--max-warnings 0).
 */
import js from '@eslint/js'
import globals from 'globals'
import reactHooks from 'eslint-plugin-react-hooks'

export default [
  { ignores: ['dist', 'node_modules'] },
  js.configs.recommended,
  reactHooks.configs.flat.recommended,
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 'latest',
      sourceType: 'module',
      globals: globals.browser,
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
    rules: {
      // Without a React plugin ESLint cannot see that <Component /> uses an import,
      // so names starting with a capital letter are exempt from "unused variable".
      'no-unused-vars': ['error', { varsIgnorePattern: '^[A-Z_]', argsIgnorePattern: '^_' }],
    },
  },
  {
    // Config files run in Node, not in the browser.
    files: ['*.config.js'],
    languageOptions: { globals: globals.node },
  },
]
