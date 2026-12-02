# Frontend development

- This is a standalone React application using JavaScript/JSX, Vite and React Router.
- Keep pages in src/pages, reusable UI in src/components, API helpers in src/lib, and styles in src/styles.
- Use TanStack Query for remote state and preserve loading, empty and error states.
- Keep API calls under /api; Vite and server.mjs proxy to FastAPI without exposing credentials.
- Run npm run lint, npm test, npm run build and the browser workflow for material changes.
- Do not reintroduce Next.js conventions or TypeScript application files.
