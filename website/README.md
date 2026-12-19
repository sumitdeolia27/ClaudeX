# ClaudeX website

The landing page for ClaudeX, built with React, TypeScript and Vite.

```
npm install
npm run dev       # http://127.0.0.1:5173
npm run build     # static site in dist/
npm run preview   # serve dist/ locally
```

## Layout

- `src/App.tsx` puts the sections in order.
- `src/components/` has one component per section: `Nav`, `Hero` (with `HeroTerminal`), `Loop` (the bento, panels in `LoopPanels`), `Phases`, `Editions`, `GetStarted`, `Footer`. `Reveal`, `SectionHead`, `CopyCommand` and `Icons` are shared.
- `src/data.ts` holds the content: phase names, profiles, the terminal script, links.
- `src/styles/` has one stylesheet per section, plus `tokens.css` (colours, fonts, reset) and `responsive.css`.

Design: MotionSites "Shipcraft" (amber look, marble hands, footer) with an "Agentlab" style bento for How it works. Fonts load from Google Fonts and the hand images from the MotionSites CDN, so those need a network connection.
