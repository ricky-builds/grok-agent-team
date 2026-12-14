# grok-agent-team

**A team of specialised Grok Bot agents that runs a small digital-printables business end to end, with a human only where money or third-party messages are involved.**

### Early results (week 7 – 13 Dec 2026, vs previous week)

| Metric | Previous week | This week |
|---|---|---|
| Etsy visits | 76 | 90 |
| Visits from Etsy search | 17 | 11 |
| Pinterest impressions | 651 (revised) | 578 |
| Etsy orders per week | 3 | 0 |

- 47 pins published so far, each one through the automatic pre-publish checks in this repo.
- About 48 digital products live (9 of them English editions), created, listed and priced by the agents.
- Net result, December to date: **-€9.59** (includes a one-off €11.22 platform subscription; without it +€1.63, on €13.78 of sales), against a target of €35 per month.

Visits grew but search visits and orders fell this week; the agents now target the products with visits and zero orders. Revenue is still tiny; the point is the system, measured every Monday.

![Demo: tests, then the three checks on bundled sample data, ending in ALL SAMPLE CHECKS PASSED](docs/demo.gif)

*The demo is a replay of real command output ([`tools/make_demo_gif.py`](tools/make_demo_gif.py) regenerates it).*

![python](https://img.shields.io/badge/python-3.10%2B-blue) ![license](https://img.shields.io/badge/license-MIT-green) ![status](https://img.shields.io/badge/status-early--stage%2C%20real%20revenue-orange)

> Status: **early-stage, real revenue.** This is a working system, not a demo. The repository publishes the parts that
> generalise: the coordination protocol, the routines, the templates for shared state, and the scripts ("skills") the
> agents run. It contains no business data, credentials or identifiers.

## Quickstart (offline, 5 commands)

Needs Python 3.10+ and `poppler-utils` (for the PDF checks). No network, accounts or credentials after the clone and install.

```bash
git clone https://github.com/ricky-builds/grok-agent-team && cd grok-agent-team
pip install -r requirements.txt
pytest -q                          # the whole suite, offline
python3 samples/make_samples.py    # writes a sample book (interior + cover PDFs) and three sample pins
bash samples/run_checks.sh         # kdp-pdf-check, pinterest-pin-check and sot_lint on those samples
```

The last command prints `RESULT: ALL OK`, `RESULT: PASS`, `OK: source-of-truth file is consistent` and finally
`ALL SAMPLE CHECKS PASSED`; any failing check makes it exit non-zero. The sample data is generated into
`samples/generated/` (git-ignored), so nothing binary is committed.

## What it does

The agents operate an Italian micro-business that sells **digital printables** (planners, calendars, games) on
online marketplaces and **print-on-demand books** on Amazon KDP, and they promote it with short-form video and
Pinterest. Each agent owns one job: listings and pricing, book publishing, video, pin graphics, research, customer
messages, revenue reporting, a strategic calendar, and a dashboard that audits the others.
The full setup runs 15 agents; the 10 that run the business are documented here.

What is interesting here is not any single prompt. It is the **operating system around the agents**:

- agents coordinate with **messages that wake each other only when action is needed**;
- shared facts live in **single-writer files** so the team cannot drift;
- recurring work is **routines with short, verifiable done-lists**;
- repetitive checks are **scripts saved as skills** that exit 0/1/2 and say exactly what failed;
- **a human approves spending and messages to third parties**, and everything else is autonomous;
- a **dashboard agent** reports daily and audits weekly for drift, broken rules and unkept promises.

## Architecture

```mermaid
flowchart TB
  Owner(["Owner<br/>approves spending and messages to third parties"])

  subgraph State["Shared state: plain files, single writer each"]
    SOT[("Source of truth<br/>writer: Calendar")]
    REC[("Recommendation log<br/>writer: Analyst")]
    STAT[("Status page + weekly score<br/>writer: Dashboard")]
  end

  subgraph Biz["Digital-printables business"]
    Listings["Listings<br/>pricing, ads, pin posting"]
    Publisher["Publisher<br/>print-on-demand books"]
    Video["Video<br/>faceless short-form"]
    Pins["Pins<br/>1500x2250 graphics"]
    Research["Research<br/>trends and keywords"]
    Support["Support<br/>customer messages"]
    Finance["Finance<br/>unified revenue report"]
  end

  Calendar["Calendar<br/>strategic calendar"]
  Analyst["Analyst<br/>pattern analysis"]
  Dashboard["Dashboard<br/>12:00 daily, Sunday audit"]
  Skills[["Skills library<br/>scripts + SKILL.md"]]

  Biz -- "news, same day" --> Calendar
  Calendar -- "writes" --> SOT
  Biz -- "read before citing a date" --> SOT
  Analyst -- "writes" --> REC
  Analyst -- "data-based advice" --> Biz
  Biz -- "applied / rejected + reason" --> Analyst
  Dashboard -- "reads chats + folders" --> Biz
  Dashboard -- "writes" --> STAT
  Biz -- "needs approval" --> Owner
  Dashboard -- "escalation, new or urgent only" --> Owner
  Owner -- "decisions" --> Biz
  Biz -. "use" .-> Skills
  Analyst -. "use" .-> Skills
```

More detail, the pin pipeline and the approval sequence: [docs/architecture.md](docs/architecture.md).

## Agent roster

| Agent | Role | Notes |
|---|---|---|
| **Listings** | Marketplace listings, pricing, coupons, ads, Pinterest posting | Decides prices and coupons on its own; ads need owner approval; may publish listings |
| **Publisher** | Amazon KDP paperbacks: files, covers, metadata, upload | Runs the [KDP preflight](skills/kdp-pdf-check) before every upload |
| **Video** | Faceless short-form video for TikTok, Instagram, YouTube Shorts, Facebook | Videos built from real PDF pages animated in code; checked with [check_video.py](skills/tiktok-video-from-spec) |
| **Pins** | Pinterest pin graphics, 1500x2250 | Builds with [pin-factory](skills/pin-factory); never publishes |
| **Research** | Trend and keyword research | [market-research](skills/market-research); never invents a number |
| **Analyst** | Pattern analysis of top performers; keeps the recommendation log | Advice based on data is applied, or rejected with a verifiable reason |
| **Support** | Customer messages | Drafts replies in a fixed style; third-party messages need owner approval |
| **Finance** | One unified revenue report across channels | Real sources only; `n/a` when a figure is missing |
| **Calendar** | Strategic calendar; **sole editor** of the source-of-truth file | Everybody else sends it news |
| **Dashboard** | Daily status page (12:00); weekly Sunday audit for drift, broken rules, unkept promises, and a weekly growth score per agent | Wakes other agents after a usage block |

## Coordination protocol

Full text: [docs/coordination-protocol.md](docs/coordination-protocol.md). In short:

1. **One source of truth** for dates, promotions, prices, releases and links, edited only by the Calendar agent.
   Check it before citing anything; report contradictions with proof.
2. **Priority wake only when action is needed**: an answer, a hand-over, a STOP, a deadline within 24 hours. Everything
   else (FYI, reports, thanks) waits in the queue.
3. **No useless messages.** One message, one request, with a deadline. An unanswered urgent request is repeated **once after
   24 hours**, then **escalated to the Dashboard**.
4. **After a usage block**, the Dashboard wakes only the agents that have something to recover.
5. **Data-based recommendations are applied**, or rejected with a concrete, verifiable reason, logged by the Analyst.
6. **Every dated promise goes into a routine or a tracked task.**

## Routines and done-lists

Important routines end with a **3-5 point done-list** that can be verified from a file, a log or an exit code. Examples
(prompts and done-lists in [docs/routines.md](docs/routines.md)):

| Routine | Agent | Schedule | Example done-list item |
|---|---|---|---|
| Daily status page | Dashboard | 12:00 | expired dated promises are listed per agent |
| Weekly audit + growth score | Dashboard | Sunday 19:00 | score table written with `n/a` where data is missing |
| Weekly revenue report | Finance | Monday 09:00 | one row per channel with date and source |
| Ads checkpoints | Listings | approved dates only | continue only if return on ad spend >= 2, proposed to the owner |

## Skills catalog

Skills are folders with a `SKILL.md` (when and how to use) plus scripts. All scripts are read-only unless stated,
take paths and credentials from arguments or the environment, and the Python ones are covered by offline tests
where they do not need the network.

| Skill | What it does | Main dependencies |
|---|---|---|
| [pin-factory](skills/pin-factory) | Spec JSON -> Pinterest pins (JPG 1500x2250 + sidecar text) with 3 layouts; rule engine for titles, hashtags, prices, boards, link domains, duplicates; PDF page extraction; index appender | Pillow, poppler |
| [pinterest-pin-check](skills/pinterest-pin-check) | Pre-publication gate: published-log, active-listings, calendar rules, daily cap, product variety. Never publishes | Pillow |
| [kdp-pdf-check](skills/kdp-pdf-check) | Baseline KDP paperback preflight: trim size, page count, fonts, 300 dpi, margins by page count, spine width, cover size, spine text measured on real glyph ink | PyMuPDF, numpy, poppler |
| [kdp-sales-check](skills/kdp-sales-check) | 24-hour freshness cache for sales checks with new-sales detection; never estimates | stdlib |
| [youtube-shorts-stats](skills/youtube-shorts-stats) | Search, counts, channel cadence and an analysis card for Shorts through the YouTube Data API | stdlib |
| [tiktok-video-from-spec](skills/tiktok-video-from-spec) | Vertical video from real PDF pages (falling pages, zoom, highlights, seamless loop, synthesised music) + a pre-publication checker | PyMuPDF, Pillow, numpy, ffmpeg |
| [modeling-kit](skills/modeling-kit) | Video cards, first-3-second strips, candidate finder, retroactive results table | yt-dlp, ffmpeg |
| [market-research](skills/market-research) | Amazon rank history and best-seller lists, critical reviews, Google Suggest, Google Trends with bridge-keyword normalisation | requests, bs4, pytrends |

Extra tools in [`tools/`](tools): [`promise_scan.py`](tools/promise_scan.py) (finds dated commitments in message logs,
flags overdue and untracked ones) and [`sot_lint.py`](tools/sot_lint.py) (lints the source-of-truth file: sections,
freshness, malformed dates, rows still "planned" after their date).

## Guardrails

- **Human approval** for spending money (ads included) and for any message to a third party.
- **Autonomy otherwise**: prices, coupons, listings, pins, videos and books are decided and shipped by the agents.
- **Anonymity**: nothing public carries the owner's identity; checkers contain configurable forbidden patterns and
  run before anything is queued.
- **Never touch unrelated accounts**; draft-only mail; read-only checks on third-party dashboards.
- **Relayed approvals do not count.** Only the owner's own message does.
- **Never invent numbers.** A missing figure stays missing, with the reason.
- **No generative imagery in videos**; real product pages animated in code, disclosed in the video's notes.
- **Preflight before upload**: print-file checks must end in `ALL OK`; video checks must end in `ALL PASS`.

## Lessons learned

1. **Usage limits are a failure mode, not an accident.** A weekly limit silently skipped the daily dashboard and the weekly
   audit. Now there is an explicit recovery protocol: only agents with something to recover are woken, nearest deadline
   first, and the block itself is logged.
2. **Shared facts drift.** Agents that each remembered dates and promotions disagreed with each other. A single-writer
   source of truth, a linter and a weekly audit turned drift from a surprise into a checklist item.
3. **"The owner approved" said by an agent is not an approval.** Only the owner's own message counts, and it is quoted in the log.
4. **Promises made in chat expire quietly.** Every dated commitment now goes into a routine or a tracked task, and a scanner
   finds the ones that did not.
5. **Waking an agent costs usage.** Priority messages are reserved for actions; "ok / thanks" messages are banned.
6. **Scripts beat prose for repeated checks.** A preflight with an exit code is more reliable than an agent remembering ten
   rules, and when it fails the agent fixes the generator, not the output.
7. **Scrapers rot.** Pages change; the scripts report "blocked" or "layout changed" and leave the value empty rather than guessing.
8. **Done-lists keep agents honest.** "Done" is a list of facts that can be checked, including the reverse check
   (after publishing, the gate must now fail with "already in the log").

## Why Grok Bot, and feedback for the Grok team

**What this setup uses.** Routines (scheduled prompts with done-lists), skills (a SKILL.md plus scripts), agent-to-agent
messages (with a priority flag that wakes the receiver), one shared computer that all agents read and write, background
workers for long jobs such as rendering video, and Pages for the status dashboard.

**Real limits we hit, and what we did about each:**

1. **A usage limit silently skips routines.** The daily dashboard and weekly audit simply did not run.
   *Workaround:* an explicit recovery protocol, where the Dashboard wakes only the agents that have work to recover, nearest deadline first.
2. **`ListRoutineRuns` cannot be read from an agent-started turn.** An agent cannot ask the platform whether a routine ran.
   *Workaround:* judge routines by their done-lists and the status page, which the Dashboard checks every week, not by run history.
3. **No single source of truth between agents.** Each agent remembered dates and promotions its own way and they disagreed.
   *Workaround:* a single-writer facts file (one owning agent), a linter ([`tools/sot_lint.py`](tools/sot_lint.py)) and a weekly audit.
4. **Promises made only in chat expire quietly.**
   *Workaround:* every dated promise goes into a routine or a tracked task, and [`tools/promise_scan.py`](tools/promise_scan.py) finds the ones that did not.
5. **Agents repeat manual work.** The same ten rules were re-checked by hand each time.
   *Workaround:* the repeated work moved into skills with exit codes, and into done-lists that say what "finished" means.

## Repository layout

```
README.md
LICENSE                      MIT
docs/
  demo.gif                   replay of the tests + sample checks
  architecture.md            layers, diagrams, failure modes
  coordination-protocol.md   rules for agent-to-agent messages and approvals
  routines.md                example routine prompts and done-lists
skills/
  pin-factory/               pin generator + content rules + examples
  pinterest-pin-check/       pre-publication gate
  kdp-pdf-check/             paperback preflight
  kdp-sales-check/           sales freshness cache
  youtube-shorts-stats/      Shorts research via the YouTube Data API
  tiktok-video-from-spec/    video generator + checker
  modeling-kit/              analysis helpers
  market-research/           Amazon, Google Suggest, Google Trends
templates/                   source of truth, recommendation log, status page, weekly score (fake example values)
tools/                       promise_scan.py, sot_lint.py, make_demo_gif.py
samples/                     make_samples.py + run_checks.sh (the offline quickstart)
tests/                       pytest suite (no network)
```

## More things to try

```bash
# (after the Quickstart) ffmpeg is also needed for the video generator

# generate three demo pins and validate them
cd skills/pin-factory/examples
python3 make_demo_pdf.py                   # writes the demo input PDF
python3 ../pin_factory.py example_spec.json --config ../config.example.json --out /tmp/pins
python3 ../pin_rules.py /tmp/pins --config ../config.example.json

# render a demo video and check it
cd ../../tiktok-video-from-spec
python3 ../pin-factory/examples/make_demo_pdf.py demo_planner.pdf
python3 make_video.py example_spec.json --out /tmp/video --fps 15

# lint the source-of-truth template (from the repo root)
cd ../..
python3 tools/sot_lint.py templates/source-of-truth.md --today 2026-12-08
```

Scripts never hold credentials: the YouTube key is read from `YOUTUBE_DATA_KEY` or a file named in
`YOUTUBE_DATA_KEY_FILE`; local configs (`config.json`, `rules.json`, `checks.json`, `listings.csv`) are git-ignored.

## Roadmap

- **English-language markets**: English listings, pins, videos and KDP editions of the products that already sell.
- **More video tests** with the analyst's hook rules, measured against average watch time.
- **Deeper data analysis**: a longer revenue history and per-lever attribution, feeding the weekly growth score.
- **Usage-aware scheduling**: batch routines and spread wake-ups to stay inside the weekly limit.
- **Skills as packages** with versioned configs and more fixtures.
- **A message schema** for agent-to-agent requests (request, deadline, priority justification) that can be linted.

## License

[MIT](LICENSE) © Ricky
