export const meta = {
  name: 'fl1-lanes',
  description: 'סבב FL1: כל מסלול נבנה בעץ עבודה משלו, וסוכן שני בודק ומתקן',
  phases: [
    { title: 'בנייה', detail: 'סוכן אחד לכל מסלול, רק בקבצים שלו' },
    { title: 'בדיקה', detail: 'סוכן שני קורא את ההנחיות ואת השינוי, ומתקן' },
  ],
}
const FL = '/tmp/claude-0/s/485016263033/scratchpad/fl'
const TREES = '/tmp/claude-0/s/485016263033/scratchpad/trees'
const REPORT = {
  type: 'object',
  properties: {
    done: { type: 'string', description: 'What was done, file by file, in short lines' },
    departures: { type: 'array', items: { type: 'string' }, description: 'Every place that departs from the brief, and why' },
    needs: {
      type: 'array',
      items: {
        type: 'object',
        properties: { file: { type: 'string' }, change: { type: 'string', description: 'The exact change, old text and new text' } },
        required: ['file', 'change'],
      },
      description: 'Changes in files this lane does not own: App.tsx, E2E specs, guide chapters, controls.json, other lanes',
    },
    checks: { type: 'string', description: 'The real last lines of vitest, eslint, prettier and typecheck' },
    unsure: { type: 'array', items: { type: 'string' }, description: 'What you could not verify, or want the lead to look at' },
  },
  required: ['done', 'departures', 'needs', 'checks', 'unsure'],
}
const read = (lane) => `Read first, whole, in this order: ${FL}/brief/RULES.md, ${TREES}/${lane}/docs/FL_PLAN.md, ${FL}/brief/LANES.md, ${FL}/brief/lane-${lane}.md, ${FL}/lanes/${lane}-sites.md; then the maps (${FL}/map-*.md) and pictures (${FL}/v2/*.png) your brief names.
Your worktree is ${TREES}/${lane} (a detached git worktree of the repository; other agents work in others). Edit and run ONLY inside it. Never touch /home/user/trade-nig-view itself. Never commit.`

const results = await pipeline(
  args.lanes,
  (lane) =>
    agent(
      `You build one lane of round FL1 of ChartLab (a personal charting app: React 19 + TypeScript strict, Lightweight Charts). You write production code that a second agent will check and the lead will merge with nine other lanes.
${read(lane.id)}
Do everything the brief asks, no more. Look at the pictures: the result should look like them. Write descriptions of your tool calls in Hebrew (the user sees them); code, comments and tests in English.
End with the report.`,
      { label: `בנייה: ${lane.name}`, phase: 'בנייה', schema: REPORT, ...(lane.effort ? { effort: lane.effort } : {}) },
    ),
  (built, lane) =>
    agent(
      `Another agent has just built one lane of round FL1 of ChartLab in a worktree. You check it as somebody who did not write it, and you FIX what is wrong, in place, under the same ownership rules.
${read(lane.id)}
Then read the whole change: \`git -C ${TREES}/${lane.id} status --short\`, \`git diff\`, and every new file. Its author's report is only a list of what to look at, not evidence: ${JSON.stringify(built ?? 'the author died before reporting: finish the lane yourself')}

Check, and fix what fails:
1. Every numbered item of the brief is done, and nothing beyond it. Every line of the sites file is dealt with (or there is a good reason).
2. The behaviour: think of the inputs that break it (loading, error, empty, an unknown symbol, a replay, two charts, a narrow window, a dialog over it, a hidden page that stays in the DOM, StrictMode's double effects, a component that unmounts while a timer or a request runs, the keyboard alone, a screen reader's name). Write a failing test for each real defect you find, then fix it.
3. The tests: revert the key line of each new behaviour for a moment and see its test fail; put it back. A test that passes either way is rewritten.
4. The size: delete what the brief did not ask for, a helper used once, a comment that repeats the code, a type that is inferred. Match the style of the file around it.
5. English only in code; numbers through format(); colours and spaces only from tokens.css; no \`any\`.
6. Run the lane's vitest files, eslint, prettier --check and \`npm run typecheck\` yourself, last.
Write descriptions of your tool calls in Hebrew. End with the report: what you found and fixed goes first in \`done\`; keep in \`needs\` everything the author listed that is right, corrected and completed.`,
      { label: `בדיקה: ${lane.name}`, phase: 'בדיקה', schema: REPORT },
    ).then((checked) => ({ lane: lane.id, built, checked })),
)
return results
