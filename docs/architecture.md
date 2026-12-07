# Architecture

The system is a team of single-purpose [Grok Bot](https://grok.com) agents that share a small amount of plain-text
state, wake each other with messages, and run scheduled routines. A human owner sits in the loop only where money
leaves the account or a message goes to a third party.

## Building blocks

| Layer | What it is | Why it exists |
|---|---|---|
| **Agents** | One Grok Bot per role, each with its own instructions, memory and working folder | Small contexts, clear ownership, no agent needs the whole picture |
| **Agent-to-agent messaging** | A "send to agent" primitive with a *priority* flag (priority = wake now; otherwise queue until the receiver's next turn) | Cheap coordination; waking costs usage, so it is rationed |
| **Shared state files** | Markdown files with a **single writer each**: source of truth (Calendar), recommendation log (Analyst), status page and weekly score (Dashboard) | Prevents drift: one place for dates, promotions and decisions |
| **Routines** | Scheduled prompts with a 3-5 point *done-list* | Anything recurring or dated is machine-triggered, not remembered |
| **Skills** | A folder with `SKILL.md` (when and how to use it) plus scripts | Repetitive work becomes code with exit codes, not prose the agent reinvents each time |
| **Human gates** | Owner approval for spending and third-party messages | Autonomy everywhere else, a hard stop where it matters |
| **Observability** | Daily status page, weekly audit, promise scan, source-of-truth lint | Drift and silent failures are found by a process, not by luck |

## System diagram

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
  Inbox["Inbox triage<br/>drafts only"]
  Skills[["Skills library<br/>scripts + SKILL.md"]]
  Personal["Personal agents<br/>fitness, skincare, deals, messaging"]

  Biz -- "news, same day" --> Calendar
  Calendar -- "writes" --> SOT
  Biz -- "read before citing a date" --> SOT
  Analyst -- "writes" --> REC
  Analyst -- "data-based advice" --> Biz
  Biz -- "applied / rejected + reason" --> Analyst
  Dashboard -- "reads chats + folders" --> Biz
  Dashboard -- "writes" --> STAT
  Dashboard -- "recovery after usage block" --> Biz
  Biz -- "needs approval" --> Owner
  Dashboard -- "escalation, new or urgent only" --> Owner
  Inbox -- "proposed replies" --> Owner
  Owner -- "decisions" --> Biz
  Biz -. "use" .-> Skills
  Analyst -. "use" .-> Skills
  Personal --- Owner
```

## Data flow: from product to pin

```mermaid
flowchart LR
  A["Listings: product PDF + listing"] -->|"launch date, link"| B["Calendar: source of truth"]
  A -->|"product PDF"| C["Pins: pin-factory spec"]
  C --> D["pin_factory.py<br/>JPG + txt"]
  D --> E["pin_rules.py<br/>content rules"]
  E -->|"0 errors"| F["Listings: check_pin.py<br/>calendar, cap, variety"]
  F -->|"RESULT: PASS"| G["Publish on the board"]
  G --> H["Log row with real pin URL"]
  H -->|"re-check must now FAIL: already in the log"| F
  B -->|"dates for date_rules"| F
```

Every box is either an agent or a script with an exit code. The only manual step is looking at the generated image
(the scripts cannot read text inside an image), and that step is in the skill's done-list.

## Approval gate

```mermaid
sequenceDiagram
  participant A as Agent
  participant O as Owner
  participant D as Dashboard
  A->>O: Request: what, cost, deadline (one message)
  alt owner answers
    O-->>A: Approval in the owner's own words
    A->>A: Quote the approval in the log, then act
  else no answer within 24 h
    A->>O: Same request, once more
    A->>D: Report: unanswered urgent request
    D->>O: Escalation in the daily status
  end
  Note over A,D: An agent relaying "the owner approved" is not an approval
```

## Why this shape

- **Single writer per shared file.** Early on every agent kept its own copy of dates and promotions; they diverged.
  One writer + a lint + a weekly audit fixed it.
- **Scripts over prose.** Anything checked more than twice (print-file preflight, pin rules, video checks, sales cache)
  is a script that exits 0/1/2 and prints exactly what failed. Agents run it and fix the *generator*, not the output.
- **Done-lists over trust.** A routine is finished when its 3-5 verifiable items are true, not when the agent says so.
- **Priority is a budget.** Usage is finite, and every wake-up spends it. The protocol says when a wake-up is justified.
- **Fail loud, never estimate.** Every research and reporting script leaves a missing figure empty and says why
  (blocked, layout changed, not read). Nothing is filled in with a guess.

## Failure modes seen and the mitigation

| Failure | Mitigation |
|---|---|
| Weekly usage limit reached: routines and the audit silently skipped | Recovery protocol: Dashboard wakes only agents with something to recover, nearest deadline first |
| Agents quote different dates | Single-writer source of truth, lint, weekly audit |
| Dated promise made in chat and forgotten | Rule: promise -> routine or tracked task; `promise_scan.py`; daily overdue list |
| "The owner approved" relayed by an agent | Only the owner's own message counts |
| Scraping breaks when a site changes its page | Scripts report `blocked` / `layout changed`, never fill in numbers; fix the script and note the date |
| Message storms between agents | Priority only for actions; no "ok/thanks"; one request per message |
