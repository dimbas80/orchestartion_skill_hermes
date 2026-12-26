# Batching Small Tasks (and One Review per Batch)

Part of subagent-driven-development. Read before dispatching any small task.

Batching cuts the bootstrap tax: every fresh session pays full context setup. Two to four small tasks in ONE coder session with ONE review beat a session and a review per task — without lowering the gate, because the gate is the review, not the session count.

## When to batch

- **Same-shape work** — the same one-line fix, constant change, or field addition repeated across files: always one batch, however many items.
- **Independent small tasks** — 2–4 plan tasks that are each: a single-file or few-line change, no new interface, a clear spec in the plan, no open design question.
- **Housekeeping waves** — renames, comment/doc updates, test pins for a re-spec'd convention.

## When NOT to batch (one task = one session = one review)

- **Side effects outside the worktree**: migrations, deploys, live config, data writes, pushes — anything whose rollback recipe differs per item.
- **Core touches**: the tasks change the same module or a shared interface (merge conflicts, review cross-talk), or touch the module the other batched items depend on.
- **Own judgment or own debugging**: a task with an open design question, a failing test to investigate, or an unpredictable scope — it needs the full attention of the loop.
- **Security-sensitive or irreversible** changes — always alone, always with the explicit owner approval the project policy demands.
- **Acceptance batteries differ** — each task names a different test battery that must be judged on its own evidence. (A shared suite is fine; separate gates are not.)
- **More than 4 items** — split into batches of ≤4; a long batch hides cross-item inconsistency exactly like a long per-item list does.

If unsure — don't batch. The saving is real but bounded; a mis-batched fix loop costs more than the saved bootstrap.

## How to batch

1. **One brief, one task.** Write the batch brief as a numbered list — every item: file(s), exact change, per-item acceptance. The plan's task texts are quoted or linked, never paraphrased. Before writing it, verify the tickets' factual claims against the current tree — file lists and test names go stale (a named test file may no longer exist), and a coder that trusts them burns a review round on the discovery. If a ticket contradicts itself (its own steps vs its recorded owner decisions), the owner decisions win — and say so explicitly in the brief; a silent resolution is indistinguishable from a coder's mistake at review time.
2. **One BASE, one report, one review package** for the whole batch. Report and review contracts stay exactly as for a single task (`workflows/<task_id>/implementation-report.md`; the reviewer gets brief + report + package).
3. **One kanban card per batch**: title names the batch (`B1`), body enumerates the items and their task ids, acceptance includes the class line — "every occurrence of this primitive in the data behaves identically" — not just item-by-item checks.
4. **Ledger**: one line per plan task as usual; the batch card id goes in each line (`Task 3 (B1): complete …`). A crash mid-batch resumes from the ledger and the card, which holds all items.
5. **Fix loop runs on the batch**: one review verdict, one fix round for the whole batch; item-scoped findings are fixed in the same round. Never split a failed batch review into per-item re-reviews.
6. **A ticket's acceptance is the batch's floor — never defer half of it to the next batch.** Batching regroups tickets; it does not weaken them. When a ticket ships a feature AND states the value is a setting, not a hardcoded constant, the batch that ships the feature ships its configurability too (DB key + UI entry), even if that key «fits better» in the next batch beside its sibling key. A deferred requirement turns a met ticket into a violated one and the review must fail the batch; two keys added back to back to the same key list across serial batches is cheaper than a rework card. The mirror trap: if a batch cannot honestly meet a ticket's acceptance, split the ticket itself (with the owner), not the acceptance.
7. **A batch queued behind an uncommitted predecessor carries a start guardrail.** When the card parent-gates on the previous batch's review and both edit one live tree, the brief states the expected tree state (committed version macro / HEAD marker) and the worker checks it first thing — on mismatch it stops with a card comment AND `kanban block` (a comment alone does not stop the run: the worker's next turn proceeds past the guardrail onto the wrong base) instead of building on it. A diff made against an assumed base is a diff no review can attribute.

## Batch review

One reviewer task per batch. Its checklist:

- each item against its brief text and acceptance;
- the class line across items (identical behaviour for identical inputs, no copy-paste drift);
- the untouched-scope guard: items that were NOT batched (core, side-effect tasks) must show no changes from this diff;
- the prior-contract guard: when the diff changes an ordering, an initialisation sequence, or a write whose ABSENCE an earlier batch's path depends on (a restore branch, a lazy-init, a marker file), re-verify that earlier batch's invariant against its review file — a batch can meet its own acceptance while making a previously reviewed path unreachable, and that regression is a blocker just like a missed item;
- report evidence: the worker's suite run must cover every battery the batch names.

A reviewer that reports "the orchestrator's decision" as cause of an inconsistency is quoting your split instruction back — re-check what the batch brief actually said for each item before treating the verdict as agreement.

## Scope addition to a RUNNING task

An owner requirement or review finding that lands while the coder card is already running is
attached by `kanban comment`, not by editing the body (already read) and not by a new parallel
card on the same files (the runs would race in one worktree). Requirements:
- the comment is a complete mini-brief: file/line anchors, exact semantics, acceptance, and
  explicitly what NOT to do (e.g. «no new HTTP requests — the data is already in the response»);
- the reviewer card gets the matching checklist addition as a comment too, so the new clause is
  verified rather than absorbed silently;
- the decision (source-of-truth choice, fallback values) is first written to the plan doc
  (D-entry) — the card references it; a comment that carries an undocumented design decision
  leaves the plan stale and the reviewer with nothing to check against.
This stays within batching: one card, one review, one verdict — additions ride the existing
serialisation instead of growing a second one.

