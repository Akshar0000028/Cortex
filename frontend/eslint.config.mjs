import js from '@eslint/js';
import hooks from 'eslint-plugin-react-hooks';
import globals from 'globals';

export default [
  {ignores:['dist/**','.next/**','node_modules/**','test-results/**','playwright-report/**']},
  js.configs.recommended,
  {files:['**/*.{js,jsx,mjs}'],languageOptions:{ecmaVersion:'latest',sourceType:'module',globals:{...globals.browser,...globals.node},parserOptions:{ecmaFeatures:{jsx:true}}},rules:{'no-unused-vars':['error',{varsIgnorePattern:'^[A-Z]',argsIgnorePattern:'^[A-Z_]'}],'no-empty':['error',{allowEmptyCatch:true}]}},
  {files:['src/**/*.{js,jsx}'],plugins:{'react-hooks':hooks},rules:{...hooks.configs.recommended.rules}},
];
