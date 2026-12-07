# Routines and done-lists

A **routine** is a scheduled prompt that wakes an agent at a fixed time. Important routines end with a **done-list** of
3-5 verifiable items: the routine is not finished until every item is true, and the agent reports the items, not just
"done". Prompts below are sanitized, English examples of the real ones.

Rules for every routine:

1. Every dated promise made to the owner becomes a routine or a tracked task the same day.
2. A routine uses only real sources and writes `n/a` where a figure is missing.
3. A routine messages the owner only when something is new or urgent.
4. After a usage block, a missed routine is recovered by the Dashboard's recovery protocol, not silently dropped.

| Routine | Owner agent | Schedule (owner's time zone) |
|---|---|---|
| Daily status page | Dashboard | every day, 12:00 |
| Weekly audit and growth score | Dashboard | Sundays, 19:00 (starts 18:55) |
| Weekly revenue report | Finance | Mondays, 09:00 |
| Inbox triage | Inbox triage | weekdays, 08:00 (Monday includes the weekend) |
| Ads checkpoints | Listings | on the approved dates only |
| Usage-limit recovery | Dashboard | when usage renews |

---

## 1. Daily status page (Dashboard, 12:00)

**Prompt (example)**

> Update the status page. Read the last 24 hours of each agent's conversation (read-only local index) and its working
> folder. For every agent write: what it is doing now, what it is waiting for from the owner, the next dated steps, and
> any dated promise that has expired without being kept. Edit the existing page; do not create a new one. Write to the
> owner only if something is new or urgent. If the owner wrote "done X", remove that request from the page and from the
> status file. Never say "all good" without having verified it.

**Done-list**

- [ ] every agent has a card with *now / waiting for owner / next steps*
- [ ] expired dated promises are listed per agent (from `promise_scan.py` and the task list)
- [ ] requests the owner marked done are removed from the page and the status file
- [ ] the status file has a dated entry; the owner was messaged only if something was new or urgent

## 2. Weekly audit (Dashboard, Sunday 19:00)

**Prompt (example)**

> Run the weekly audit of drift. (1) Compare the shared source-of-truth with what each agent last said about dates,
> promotions and links; list contradictions. (2) Check the fixed rules (anonymity, approvals, no unapproved spending) in
> the week's outputs; list any breach. (3) List dated promises that expired without being kept, per agent.
> (4) Check that every important routine ran and met its done-list. (5) Write the **weekly growth score**: numbers only
> from real sources (revenue history, working files, agent chats), `n/a` when missing; a table with totals, results per
> lever and per agent, and targets for next week; send each agent its own targets with normal priority. Put 2-3 lines of
> score in the message to the owner.

**Done-list**

- [ ] contradictions with the source of truth listed (or "none found", with what was compared)
- [ ] rule breaches listed (or none)
- [ ] expired promises listed per agent
- [ ] growth-score table written with `n/a` where data is missing, and targets sent to each agent
- [ ] owner message contains the 2-3 score lines

## 3. Weekly revenue report (Finance, Monday 09:00)

**Prompt (example)**

> Read the sales exports and the marketplace dashboards (read-only). Append one row per channel to the revenue history
> file with the date and the source. Do not estimate: if a channel could not be read, write `n/a` and the reason.
> Send the report to the owner and a one-line summary to the Dashboard.

**Done-list**

- [ ] one row per channel with date and source
- [ ] unreadable channels marked `n/a` with the reason
- [ ] report sent; summary sent to the Dashboard (normal priority)

## 4. Inbox triage (weekdays, 08:00)

**Prompt (example)**

> Read new mail since the last run (the weekend on Mondays). Classify: needs the owner, can wait, noise. Show the owner
> the important items and proposed replies in chat. **Draft only: never send, and never create drafts in the mailbox,
> unless the owner replies "send".**

**Done-list**

- [ ] new mail classified; important items shown in chat
- [ ] a proposed reply exists for every item that needs one
- [ ] nothing was sent

## 5. Ads checkpoints (Listings, approved dates only)

The owner approves a small, measurable daily ad budget, on a named set of listings, for a fixed window.

**Prompt (example)**

> On the first checkpoint date, read ad spend, orders and revenue. If there are **no orders**, stop the ads. On the
> second checkpoint date, continue **only if return on ad spend is at least 2**, and propose the continuation to the owner
> (it is spending). Record every reading with date and source.

**Done-list**

- [ ] readings recorded with date and source
- [ ] first checkpoint: ads stopped if no orders
- [ ] second checkpoint: continuation proposed to the owner only if return on ad spend >= 2, otherwise stopped

## 6. Usage-limit recovery (Dashboard, when usage renews)

**Prompt (example)**

> Usage has renewed. Find the routines and dated promises that were skipped during the block. Write only to the agents
> that have something to recover, starting from the nearest deadline; the others resume without announcements. Record the
> block and the recovery in the status file.

**Done-list**

- [ ] the skipped routines and expired promises are listed
- [ ] only the agents with something to recover were woken
- [ ] the status file records start and end of the block

---

## Writing a good done-list

- 3-5 items, each checkable from a file, a log or a command exit code.
- Prefer facts ("the log row with the real URL exists") to intentions ("published").
- Include the "reverse check" when possible: after publishing a pin, re-running the gate must now FAIL with
  "already in the log".
