# Creative Fatigue Decay Forecaster (Claude skill)

[![Tests](https://github.com/sproutsfyi/creative-fatigue-decay-forecaster/actions/workflows/tests.yml/badge.svg)](https://github.com/sproutsfyi/creative-fatigue-decay-forecaster/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/sproutsfyi/creative-fatigue-decay-forecaster)](https://github.com/sproutsfyi/creative-fatigue-decay-forecaster/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

A free [Claude Code](https://claude.com/claude-code) skill that tells you **which Meta (Facebook/Instagram) ads are wearing out, why, and how many days you have before each one stops being profitable**.

**[Product page](https://sprouts.fyi/creative-fatigue-decay-forecaster)** · **[Documentation](https://sproutsfyi.github.io/creative-fatigue-decay-forecaster/)** · **[Free API key](https://sprouts.fyi/auth/github)**

![Creative Fatigue Decay Forecaster readout table by Sprouts for 5 sample Meta ads at a $30 target CPA, showing each ad's diagnosis, fatigue score, CPA now and in 7 days, and days until it breaches the target](docs/assets/creative-fatigue-forecast-readout.png)

*Real output from the bundled sample export (`fixtures/sample_meta_export.csv`). Sample data, illustrative only.*

Each ad gets one of four plain-English diagnoses:

| Diagnosis | What it means | What to do |
|---|---|---|
| **Hook Fatigue** | Fewer people stop scrolling in the first 3 seconds | Make a new opening (hook, thumbnail, first line) |
| **Body Fatigue** | People still stop, but stop watching or clicking | Keep the hook, change the middle/offer/CTA |
| **Auction CPM Inflation** | The ad is fine, ad space got more expensive | Change audience or placements before replacing the ad |
| **Healthy Scaling** | No meaningful fatigue | Keep going |

## Screenshots

![Diverging bar chart of the change in hook rate, hold rate, click-through rate and CPM for each sample ad over 14 days. The Hook Fatigue ad shows hook rate down 42% and CTR down 32% with CPM up 1%. The Body Fatigue ad shows hold rate down 37%. The Auction CPM Inflation ad shows CPM up 56% with CTR down only 2%.](docs/assets/creative-fatigue-signal-breakdown.png)

*Why each ad got its diagnosis. Hook rate falling with flat CPM means hook fatigue; CPM rising while engagement holds means auction inflation.*

![Terminal output of the local sanitizer script: 5 creatives and 70 rows ready, one ad dropped for low volume, and a mapping of one-way codes such as creative_ae5f6cf179 to ad names that is printed only on the user's screen.](docs/assets/creative-fatigue-local-sanitizer.png)

*Step 1 runs on your computer. Ad names become one-way codes before anything is sent to the forecasting server.*

## Privacy

Your CSV **never leaves your computer as-is**. Before anything is sent, a small script on your machine (`scripts/sanitize.py`):

1. Replaces every **Ad ID + Ad name** with a one-way code like `creative_3fa91c0d2e` (the first 10 characters of a SHA-256 hash). Your naming conventions, product names and campaign structure stay private. The code can't be turned back into the name.
2. Sends **only daily numbers** (impressions, reach, spend, clicks, results, video plays) for those codes.
3. Blocks files that contain hidden instructions or spreadsheet formulas (see Troubleshooting).

The server stores no ad data. Your API key is stored only as a SHA-256 hash.

## 3-minute quickstart

**1. Get a free API key (30 seconds).** Click: **[https://sprouts.fyi/auth/github](https://sprouts.fyi/auth/github)**
Sign in with GitHub. The page shows your key **once** and the exact command for step 3. Copy both.
(Your GitHub account must be at least 30 days old. Signing in again replaces your old key.)

**2. Install the skill.**

```bash
git clone https://github.com/sproutsfyi/creative-fatigue-decay-forecaster.git ~/.claude/skills/creative-fatigue-decay-forecaster
pip install pandas numpy
```

**3. Connect Claude Code to the forecaster** (paste the command from step 1; it looks like this):

```bash
claude mcp add --transport http sprouts https://sprouts.fyi/mcp --header "Authorization: Bearer sk_live_YOUR_KEY"
```

## 30-second test

Open Claude Code and type:

> Use the creative fatigue decay forecaster on `~/.claude/skills/creative-fatigue-decay-forecaster/fixtures/sample_meta_export.csv` with a target CPA of $30.

You should see 5 ads diagnosed (one Hook Fatigue, one Body Fatigue, one Auction CPM Inflation, two Healthy Scaling) and 1 ad skipped for low volume.

Then try your own export:

> Forecast creative fatigue for `~/Downloads/my-meta-export.csv`. My target CPA is $45.

## Required CSV columns (10)

In Meta Ads Manager: **Ads** tab → **Breakdown → By Time → Day** → **Columns → Customize** and include these columns → **Reports → Export table data → .csv**. Export **14+ days** for best results.

| # | Column name in Meta export | Also accepted | Used for |
|---|---|---|---|
| 1 | Ad ID | `ad_id` | Hashed locally, never sent |
| 2 | Ad name | `ad_name` | Hashed locally, never sent |
| 3 | Day | `Date`, `Reporting starts` | Daily trend |
| 4 | Impressions | | Volume, CPM, CTR |
| 5 | Reach | | Frequency |
| 6 | Amount spent (USD) | `Amount spent`, `Spend` | CPM, CPA |
| 7 | Link clicks | `Clicks` | CTR |
| 8 | Results | `Conversions`, `Purchases` | CPA |
| 9 | 3-second video plays | `3-second video views` | Hook rate (use 0 for image ads) |
| 10 | ThruPlays | | Hold rate (use 0 for image ads) |

Extra columns are fine and are ignored (they are still checked for hidden instructions). Ads with fewer than **5 active days** or **1,000 impressions** are skipped because there isn't enough data to forecast.

## Troubleshooting (plain English)

| You see | What it means | Fix |
|---|---|---|
| `REJECTED: Missing required column(s): ...` | A column from the table above isn't in your export | Add it under Columns → Customize and export again |
| `REJECTED: Spreadsheet formula injection detected` | A cell starts with `=`, `+`, `-` or `@`, which spreadsheet apps can run as a formula | Rename the ad, or remove that cell. Negative numbers are not valid here either |
| `REJECTED: Prompt-injection marker detected` | A cell contains text like `{{`, `eval(`, `exec(` or "ignore previous instructions" | Rename that ad/cell. This protects Claude from instructions hidden in data |
| `REJECTED: clicks (...) cannot exceed impressions` | A row has impossible numbers, usually a column mix-up | Check that "Link clicks" and "Impressions" are the right columns |
| `REJECTED: No creatives have at least 5 active days...` | The date range is too short or spend too low | Export a longer range (14–30 days) |
| `'date' is not a valid date` | The Day column has an unusual format | Use YYYY-MM-DD dates (Meta's default) |
| `ModuleNotFoundError: pandas` | Python libraries not installed | `pip install pandas numpy` |
| `401 unauthorized` | Key missing, mistyped or replaced | Get a new key at the link in step 1 and re-run `claude mcp add` (first `claude mcp remove sprouts`) |
| `429 rate_limited` | More than 20 requests in a minute | Wait one minute |
| Claude doesn't use the skill | Skill folder in the wrong place | It must be at `~/.claude/skills/creative-fatigue-decay-forecaster/SKILL.md`. Restart Claude Code |

## Run the sanitizer yourself

```bash
python3 scripts/sanitize.py fixtures/sample_meta_export.csv --target-cpa 30 -o payload.json --mapping
```

`--mapping` prints which `creative_...` code is which of your ads (to your screen only). Exit code `0` = OK, `1` = rejected.

## For developers

```bash
pip install -r requirements-dev.txt
pytest -q
python3 scripts/generate_sample_data.py   # regenerate the synthetic fixture
```

The forecasting model runs on a hosted server and is not part of this repository. This repository contains only the local sanitizer and the Claude Code skill. MIT licensed.

## FAQ

### What is creative fatigue in Meta ads?
Creative fatigue is when an ad's results get worse because the same people have seen it too often. Fewer viewers stop on it, fewer click, and the cost per result rises even though the targeting did not change.

### How does the forecaster tell creative fatigue apart from rising auction costs?
It compares how hook rate, hold rate and click-through rate changed against how CPM changed over the same days. If engagement holds while CPM climbs, the ad is fine and the auction got more expensive, so it is labeled Auction CPM Inflation instead of fatigue.

### What is the difference between hook fatigue and body fatigue?
Hook fatigue means fewer people stop scrolling in the first 3 seconds, so the fix is a new opening. Body fatigue means people still stop but stop watching or clicking, so the fix is a new middle, offer or call to action under the same hook.

### How much data does it need?
Each ad needs at least 5 active days and 1,000 impressions, or it is skipped. A daily export of 14 days or more gives the most reliable read.

### Does it send my ad names or account data to a server?
No. A script on your computer replaces every Ad ID and Ad name with a one-way code before anything is sent, and only daily numbers for those codes leave your machine. The server stores no ad data, and your API key is stored only as a SHA-256 hash.

### Is the Creative Fatigue Decay Forecaster free?
Yes. Sign in with GitHub at sprouts.fyi/auth/github to get a free API key. The same key also works for the Competitor Ad Copy Gap Analysis skill. Each key allows 20 requests per minute.

### Is the forecast a guarantee?
No. Forecasts are statistical estimates from the days you export. Treat them as an early warning and confirm with your own tests.

More answers are in the [documentation](https://sproutsfyi.github.io/creative-fatigue-decay-forecaster/#faq).

## More free skills from Sprouts

- [Unslop: Growth Marketing](https://github.com/sproutsfyi/unslop-growth-marketing): finds and fixes AI slop in ads, landing pages, email, push, dashboards and decks. No key.
- [ClipLens](https://github.com/sproutsfyi/cliplens): turns YouTube, TikTok and Instagram links into checked transcripts, exact quotes and growth insights. No key.
- [Next Dollar](https://github.com/sproutsfyi/next-dollar): shows which channel, ad set or placement should get your next ad dollar.
- [Competitor Ad Copy Gap Analysis](https://github.com/sproutsfyi/competitor-ad-copy-gap-analysis): finds the hooks and objections competitors use on Meta and TikTok that you don't.

## About

Made by [Sprouts](https://sprouts.fyi). Questions and bugs: [open an issue](https://github.com/sproutsfyi/creative-fatigue-decay-forecaster/issues/new/choose) or read [CONTRIBUTING.md](CONTRIBUTING.md). If the forecast helped you replace an ad in time, a star helps other media buyers find it.

License: [MIT](LICENSE).
