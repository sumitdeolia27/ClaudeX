export const REPO_URL = 'https://github.com/sumitdeolia27/ClaudeX'

/** The desktop app, attached to the latest GitHub release as ClaudeX-Studio.exe. */
export const DOWNLOAD_URL = `${REPO_URL}/releases/latest/download/ClaudeX-Studio.exe`
export const RELEASES_URL = `${REPO_URL}/releases`

export const NAV_LINKS = [
  { href: '#loop', label: 'How it works' },
  { href: '#phases', label: 'Phases' },
  { href: '#editions', label: 'Editions' },
  { href: '#download', label: 'Download' },
  { href: '#start', label: 'Get started' },
]

/** The 25 phase titles, in order (from the phase files in the ClaudeX repo). */
export const PHASES = [
  'Problem Definition & Requirements', 'Feature Planning', 'UI/UX Design', 'Frontend Requirements',
  'Backend Requirements', 'Database Design', 'Dataset Requirements', 'AI/ML Model Requirements',
  'Recommendation System Requirements', 'Security', 'Testing', 'Important Edge Cases', 'Performance',
  'Scalability', 'API Design', 'DevOps & Deployment', 'Monitoring', 'Analytics', 'Documentation',
  'Project Diagrams', 'Project Research', 'Legal & Privacy', 'Project Quality', 'Final Evaluation',
  'Presentation / Viva',
]

export type Profile = 'all' | 'game' | 'cli'

/** Phase ids each profile drops (README: "The phase plan"). */
export const DROPS: Record<Profile, number[]> = {
  all: [],
  game: [7, 8, 9],
  cli: [3, 4, 5, 6, 7, 8, 9, 15],
}

export const PROFILES: { id: Profile; title: string; hint: string; count: number }[] = [
  { id: 'all', title: 'Everything', hint: '--no-profile forces the full plan', count: 25 },
  { id: 'game', title: 'A browser game', hint: 'no ML, no recommender, adds a core loop', count: 23 },
  { id: 'cli', title: 'A command-line tool', hint: 'no GUI, no server, no API', count: 17 },
]

export const GAME_EXTRA_PHASE = { n: 26, t: 'Game Design & Core Loop' }

/** [cssClass, text]. An empty class means plain text. */
export type Seg = [string, string]
export type TermLine = { segs: Seg[]; side?: number; caret?: boolean }

/** Example output of a run, shown in the hero terminal. Illustrative, in the CLI's format. */
export const TERMINAL_SCRIPT: TermLine[] = [
  { segs: [['c-d', '$'], ['', ' python -m claudex run '], ['c-s', '--run space-attack'], ['', ' '], ['c-s', '--via cli']] },
  { segs: [['c-d', 'mode:     '], ['c-t', 'cross-vendor'], ['', ' - authorship alternates']] },
  { segs: [['c-d', 'phases:   '], ['', '23 '], ['c-d', '(profile: game)']] },
  { segs: [['c-d', '──────────────────────────────────────']], side: 15 },
  { segs: [['c-p', 'phase 15'], ['', '  API Design']] },
  { segs: [['', '  '], ['c-p', 'claude'], ['', '  propose   '], ['c-d', 'draft written']] },
  { segs: [['', '  '], ['c-t', 'gpt   '], ['', '  critique  '], ['c-s', '3 blocking gaps']] },
  { segs: [['', '  '], ['c-p', 'claude'], ['', '  revise    '], ['c-d', 'gaps addressed']] },
  { segs: [['', '  '], ['c-t', 'gpt   '], ['', '  judge     score '], ['c-k', '87/100'], ['', ' -> '], ['c-ok', 'ACCEPT']] },
  { segs: [], side: 16 },
  { segs: [['c-p', 'phase 16'], ['', '  DevOps & Deployment']] },
  { segs: [['', '  '], ['c-t', 'gpt   '], ['', '  propose   '], ['c-d', 'draft written']] },
  { segs: [['', '  '], ['c-p', 'claude'], ['', '  critique  '], ['c-s', '2 blocking gaps']] },
  { segs: [['', '  '], ['c-t', 'gpt   '], ['', '  revise    '], ['c-d', 'gaps addressed']] },
  { segs: [['', '  '], ['c-p', 'claude'], ['', '  judge     score '], ['c-k', '91/100'], ['', ' -> '], ['c-ok', 'ACCEPT']] },
  { segs: [], side: 17 },
  { segs: [['c-p', 'phase 17'], ['', '  Monitoring']] },
  { segs: [['', '  '], ['c-p', 'claude'], ['', '  propose   ']], caret: true },
]

export const HAND_LEFT =
  'https://d2ol7oe51mr4n9.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/4c029f38-d0a0-46d1-9ebc-3edcdaa11fc1.png'
export const HAND_RIGHT =
  'https://d2ol7oe51mr4n9.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/7eba3f06-a99e-44b8-bd46-7ccfaf6b2363.png'
