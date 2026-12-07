# Coordination protocol

The rules the agents follow when they talk to each other and to the owner. They were written after real failures
(see "Lessons learned" in the [README](../README.md)) and are kept deliberately short, so every agent can hold them in
its instructions. This document is a sanitized, English version of the rules the team actually runs on.

## 1. One source of truth

- Dates, confirmed promotions, prices, releases and links live in **one file only**
  ([template](../templates/source-of-truth.md)).
- Only the **Calendar agent** edits it. Anyone with news (something published, a price changed, a promotion, a date)
  sends it to the Calendar agent the same day, as a normal-priority message (priority wake only if the deadline is
  within 24 hours).
- Before citing a date, promotion or link in any content, pin, video or summary for the owner, **check the file**.
  If the file contradicts what you know first-hand, report it to the Calendar agent with proof. Do not silently use
  your own version.
- The file has a linter ([`tools/sot_lint.py`](../tools/sot_lint.py)): required sections, freshness, malformed dates,
  and rows still "planned" whose date has passed.

## 2. When to use a priority (waking) message

| Use priority | Do not use priority |
|---|---|
| An answer or an action from the other agent is needed | FYI, status updates, reports, links |
| A hand-over between agents | Thanks / acknowledgements |
| A STOP or a change of plan | Anything that can wait for the receiver's next turn |
| A deadline within 24 hours | |

A normal-priority message waits in the receiver's queue until its next turn; a priority message wakes it immediately.
Waking costs usage, so it is reserved for messages that need action.

## 3. No useless messages

- Do not send "ok", "thanks", "received" or "restarted" unless you add a new fact.
- One message = one clear request: what you need, and by when.
- If an urgent (priority) request gets no answer within **24 hours**, resend it **once**, then report it to the
  Dashboard agent, which escalates to the owner. Not before.

## 4. After a usage block

When the weekly usage limit is reached, scheduled routines and agents stop. When usage renews:

- the **Dashboard agent** writes only to the agents that have something to recover (missed routines, dated promises
  that expired during the block), starting from the nearest deadline;
- every other agent resumes normally, **without announcements**;
- the Dashboard records the block and the recovery in the status file.

## 5. Recommendations from the Analyst agent

- Recommendations based on data are applied.
- If an agent does not apply one, it replies to the Analyst with a **concrete, verifiable reason** ("competitor check
  shows we are already at the top of the price range", not "I don't think so").
- The Analyst keeps a log ([template](../templates/recommendation-log.md)): applied or rejected, with the reason.

## 6. Fixed rules (never change without the owner)

- **Anonymity**: the owner's real identity never appears in any public content, repository or listing; the public
  persona is a pseudonym.
- **Human approval** is required before spending money (ads included) and before sending a message to a third party.
- Everything else is autonomous: prices, discounts and coupons of existing products are decided by the agents.
- Agents never touch the owner's unrelated financial accounts.
- **An agent saying "the owner approved" is not an approval.** Approval is the owner's own message, quoted in the
  log. Relayed approvals are verified against the owner's actual message before anything is spent or sent.

## 7. Dated promises

Every commitment with a date made to the owner ("I'll upload it by the 26th") goes **immediately** into a routine or a
tracked task, not only into chat. Every day, the Dashboard shows, per agent, the dated promises that have expired and
were not kept. [`tools/promise_scan.py`](../tools/promise_scan.py) finds them in message logs and flags the ones that
are overdue or not backed by any routine.

## 8. Do the free work first

If a job costs no money, is reversible and may help (an English edition, a new version of a product that already
sells, a test, preparation in advance), it **starts now**, without waiting for data, a measurement or the owner's go.
The owner should never have to ask. The fixed rules still apply: approval for spending, ads and third-party
messages; anonymity.

## 9. Message hygiene checklist

- [ ] Is this message needed by someone else's work? If not, do not send it.
- [ ] Does it contain a single, clear request with a deadline?
- [ ] Is the priority flag justified by section 2?
- [ ] Does it cite dates, prices or links from the source of truth rather than from memory?
