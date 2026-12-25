# Fine Print frontend

Next.js, React and TypeScript.

Start the server first, see "Run the app" in the main README. Then:

```bash
npm install
npm run dev          # open the address it prints
npm run dev:sample   # replays a saved run, without the server
npm run build        # checks the types too, run it before you push
```

One page with three panels: sources, review and studio. `src/app/page.tsx` shows `src/components/Workspace.tsx`, which holds what the panels share. Each panel has its own file in `src/components/`.

`src/lib/api.ts` is the only file that knows where the data comes from. `next.config.ts` passes `/api/...` on to the server at `http://127.0.0.1:8000`. Set `FINEPRINT_SERVER` to use another address (also when you build).
