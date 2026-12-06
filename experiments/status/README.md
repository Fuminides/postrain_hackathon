# Status dashboard

The data behind the project-status dashboard (a private claude.ai artifact, Data type): `board.json` (headline),
`asks.json` (what waits on the user), `jobs.json` (what each machine runs now), `steps.json` (the plan E02 to E15, with
status and dependencies; `row` places the box in the flow, `needs` draws the arrows) and `events.json` (newest first).
`index.html` is the page. Claude on PEANUT updates these files and re-uploads them to the artifact as things change.
