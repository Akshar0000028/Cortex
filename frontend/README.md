# Cortex frontend

Standalone React with JavaScript/JSX, React Router and Vite. FastAPI lives in `../backend`.

```bash
npm ci
npm run dev
```

Open http://localhost:3000. The backend should be running on http://127.0.0.1:8000. `/api` requests are proxied to it, including cookies and SSE. Set API_INTERNAL_URL if the backend runs elsewhere.

Source layout:

- `src/main.jsx`: application entry and client routes.
- `src/pages`: landing page, documentation and observability workspace.
- `src/components`: reusable UI, trace workflows and administration.
- `src/lib`: JavaScript API client, formatting and tests.
- `src/styles`: shared design system and themes.

For a production build run `npm run build`, then `npm start`. `server.mjs` serves `dist/`, handles React Router deep links, and proxies API requests using the runtime API_INTERNAL_URL setting. It uses Node's standard library and requires no backend credentials in the browser bundle.

Run `npm run lint`, `npm test` and `npm run build` for local checks. Run `npm run test:e2e` with both services available for browser verification. There are no default account credentials; create an account in the workspace.
