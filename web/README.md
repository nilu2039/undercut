# Undercut web

The ask page: a question box that calls the API's `POST /ask` and shows the answer with its
citations linked to the FIA documents. Next.js, Tailwind + shadcn/ui, React Query and Axios.

```bash
npm install
npm run dev        # http://localhost:3000; needs `uv run undercut serve` (API on :8000)
```

`NEXT_PUBLIC_API_URL` (see `.env.example`) points the browser at the API and is fixed at build
time. The API must list this site's origin in `CORS_ORIGINS`.

Checks: `npm run lint`, `npx tsc --noEmit`, `npm test`, `npm run build`.
