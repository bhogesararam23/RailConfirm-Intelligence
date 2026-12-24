import nextCoreWebVitals from 'eslint-config-next/core-web-vitals';

const config = [
  { ignores: ['.next/**', 'node_modules/**', 'playwright-report/**', 'test-results/**', 'next-env.d.ts'] },
  ...nextCoreWebVitals,
  {
    rules: {
      // Pages here load from the local backend when they mount and show "loading" while
      // they do. The rule is a performance hint aimed at derived state, not a bug check.
      'react-hooks/set-state-in-effect': 'off',
    },
  },
];

export default config;
