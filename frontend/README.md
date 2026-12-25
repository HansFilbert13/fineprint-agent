# Fine Print frontend

Next.js, React and TypeScript.

```bash
npm install
npm run dev      # open the address it prints
npm run build    # checks the types too, run it before you push
```

One page with three panels: sources, review and studio. `src/app/page.tsx` shows `src/components/Workspace.tsx`, which holds what the panels share. Each panel has its own file in `src/components/`.

`src/lib/api.ts` is the only file that knows where the data comes from. For now it replays one saved run of the synthetic company (`src/lib/sample_run.json` and `public/sample/`), so no model is called.
