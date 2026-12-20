# Rights and Ledger

The module no other clipper tool ships: proof of permission and money.

## Record for every clip

- Campaign name, brief URL, rate per 1,000 verified views, budget,
  minimum payout, max per clip, paid viewer countries, deadline.
- Source footage and the exact permission basis from the brief.
- Platform, post URL, post time, views, verified views, estimated
  earnings, payout status, rejections, and copyright notices.

## Commands

```bash
clipper campaign --name "Example" --platform youtube --rate 2.00 --budget 9550 --max-per-clip 600
clipper clip --title "Hook title" --platform youtube --campaign-id 1 --permission "Campaign brief section 2"
clipper warmup --account Jasonwannaclip --platform youtube --date 2026-12-21 --minutes 25 --feed-in-niche 8 --feed-total 12
clipper report
```

## Rules

- Campaign permission covers only that campaign's material, within its
  rules. It never authorizes clipping the creator outside the campaign.
- Views from unpaid countries earn zero in tiered campaigns; check viewer
  geography in analytics from the first clip.
- Stop using a source when permission ends or a rights holder objects.
- Earnings are estimates until the marketplace confirms them.
