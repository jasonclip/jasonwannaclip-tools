# Clip Selection

Find the strongest 15-45 second moments in campaign footage.

## Workflow

1. Transcribe with word timestamps: `clipper transcribe footage.mp4 --model small`.
2. Rank candidates: `clipper highlights transcript.json --min 15 --max 45 --keywords "campaign,keywords"`.
3. Score every candidate on five axes: hook strength, emotional payoff,
   quotability, self-contained story, and speech density.
4. Snap clip edges to sentence boundaries. Never start or end mid-sentence.
5. Prefer moments with a question, conflict, reveal, punchline, or strong
   emotion in the first 3 seconds.
6. For movie/TV footage without dialogue, use scene boundaries and visual
   action instead of transcript density.
7. Show the ranked list with hook, duration, and reason before rendering.
   The account owner approves which clips get made and posted.

## Rules

- Only clip footage the campaign brief authorizes.
- Do not repost the same moment with cosmetic changes.
- Keep the candidate JSON with the clip so decisions stay auditable.
