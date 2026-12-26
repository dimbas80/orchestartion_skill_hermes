# Model Gate — full mechanics (SKILL.md holds the required 4-step summary)

## Confirm Models & Providers Before Dispatch (REQUIRED GATE)

Before creating ANY kanban tasks for a plan, confirm the model map with your
human partner. Providers differ in reliability (some — like anymodel — have
temporarily unavailable models or paused subscriptions), and a worker that
discovers a dead provider mid-task burns the budget of the whole run.

1. Build the map: **every executor profile the plan will touch** (coder,
   reviewer, architect — whoever the routing policy assigns tasks to) →
   provider/model, read from each profile's `config.yaml`
   (`model.provider`, `model.default`). The reviewer is part of the map:
   the final whole-branch review is a capable-model job by design.
   When the user names a model in shorthand (e.g. «deepseek-flash»), resolve it
   to the exact model id from `config.yaml`/`custom_providers` (e.g. `deepseek-v4-flash`)
   and state what you set — never write a shorthand that is not a real model id.
   **A provider's id namespace is not the profile's default string.** The same
   model usually has a different id per provider (a bare `glm-5.3-flash` on one,
   a slash-prefixed `glm/glm-5.3` on another), and the profile default is only
   valid for the provider that profile is configured with. When the approved map
   names provider P + model M, list P's own models (`GET <base_url>/models` with
   that provider's key) and copy the id it returns verbatim; an id from the wrong
   namespace fails at worker spawn, after the claim, not at creation.
2. Present it as a table and ask for explicit approval. For unreliable
   providers, propose the fallback: which profile/model takes over.
3. Offer a cheap health-check per executor (a one-token test call through that
   profile) — recommended for flaky providers before a long run. Probe with the
   exact id you are about to pin, using the profile's OWN `.env` key, not the
   orchestrator's: the same vendor key can return 429 "Insufficient balance" on
   one base path and 200 on another (vendors host several API planes under one
   domain, and the profile's `.env` may omit the base override) — try the
   vendor's alternate documented base path before declaring the key or model dead.
   Read the result correctly: a 200 with empty
   content is a working model (reasoning models often emit no text at a tiny
   `max_tokens`), while an empty or non-JSON body is a retry, not a verdict —
   probe twice before calling a provider dead, then report it and ask which
   fallback to apply instead of swapping on your own.
   **Резолв шорт-формы и заголовок сессии.** Шорт-форму владельца («opencode/deepseek»,
   «anymodel/gpt-…-review») резолвить в точный id через `GET <base_url>/models` с ключом
   из `.env` ИМЕННО этого профиля: id приходят в namespace провайдера
   (`deepseek-v4.1-flash`, `cx/gpt-6.2-sol-review`), шорт-форма в id не превращается.
   У части провайдеров `POST /chat/completions` без обязательного заголовка сессии отвечает
   400 `MissingSessionID` (OpenCode Go — `x-opencode-session: <любой id>`) — это не мёртвая
   модель и не битый ключ: добавить заголовок и повторить.   Воркер Hermes этот заголовок шлёт
   сам, поэтому для гейта достаточно `/models` (200) + повтора с заголовком; `/models` без
   заголовка уже доказывает ключ и base_url.
   Быстрый офлайн-источник точных id — `~/.hermes/profiles/<profile>/provider_models_cache.json`:
   ключи верхнего уровня = id провайдеров (`opencode-go`, `openrouter`, …), внутри — списки id
   моделей (`subq-savant-1.4-free`). Отображаемое имя из чата («SubQ Savant 1.4 Free»,
   «opencode/…») с id не совпадает — сначала найти id в кэше (или `/models`), потом
   `--provider <id провайдера> --model <точный id>`.
4. Record the approved map in the ledger and in the first kanban task's body.
5. NEVER switch a profile's model/provider silently mid-run. If a provider dies
   (worker fails on an unavailable model, the circuit breaker trips):
   `kanban_block` the task, ask your human partner which fallback to use,
   apply it, unblock. A silent model swap is a decision made in secret.
6. **The gate is enforced, not advisory.** Skipping it does not merely break
   policy — a supervisor (the mentor/наставник) auto-blocks the task with
   "Model Gate: модель не утверждена" before the worker runs. There is no
   fast path; the first dispatch is where the block lands.

**"Approval" can mean changing the executor's model — two mechanisms, pick by scope.**
The approved map may disagree with a profile's `config.yaml` (e.g. the profile sits on
`custom:anymodel / am/minimax-m3`, the user wants `zai / glm-5.3-flash`):
- project-specific choice → pin it per task: `hermes kanban set-model [--provider P] <task_id> <model>`
  (the profile's global config stays untouched for its other projects);
  **when batch-pinning a wave, pin by ASSIGNEE, not by card** — a copy-paste pin
  loop over every card applies the implementer's model to the reviewer card too,
  and a reviewer on a non-approved model is a gate violation the review seat
  only surfaces after the run. Before dispatch, diff the pin list against the
  approved map per PROFILE (coder-card pins vs reviewer-card pins), not per card.

**A recorded project decision can diverge from the profile's current `config.yaml`** — a provider/model was switched after the last recorded approval, so the config default and the ledger map disagree. The recorded approval wins: pin at creation from the ledger's map and state the divergence to the user explicitly. Do not silently run on the config default, and do not silently patch the config to match the ledger either — the divergence itself is a gate finding to surface.

**Set-model, then dispatch — never in one blind batch.** The CLI syntax is positional:
`hermes kanban set-model <task_id> <model> --provider <P>` — there is no `--model=` flag, and a
wrong flag makes the whole `set-model` call fail. If dispatch runs in the same batch after a
failed set-model, the task spawns on the profile default — an unapproved model in a live run.
Before dispatching: confirm the pin landed (the CLI prints "Set model override … applies on next
dispatch"); after dispatching, confirm the RUNNING worker uses it — grep the assignee profile's
`logs/agent.log` for the new session id (`Session:` line in the task's board log) and read the
`provider=… model=…` on its API-call lines. `show --json` key names have differed across
versions; the log line is the ground truth.
**Race-free form — pin AT CREATION.** `hermes kanban create` takes `--model`/`--provider`
directly, and the daemon claims a ready card within seconds; a `set-model` run after `create`
is stamped «applies on next dispatch», so a worker already spawned keeps the profile default
(an unapproved live run). Pass the pin at create, read `model_override`/`provider_override`
back from the create `--json`, and reserve `set-model` for cards whose run has not started.
Full CLI mechanics and the other create-time races (parent edge, body): references/board-ops.md.

**Re-pinning a RECLAIMED card races the dispatcher daemon — order `block` → `set-model` → `unblock`.** `reclaim` releases the claim and returns the card to `ready`, and the daemon (or a concurrent `dispatch`) re-claims a ready card within seconds; a `set-model` issued after the reclaim can land after the new worker already started on the OLD pin — the card shows the new override, while the running session's `conversation turn: … model=… provider=…` line shows the old one. Read that line (or the first `API call #` of the new session id) before trusting the pin; on a mismatch `reclaim` again and re-dispatch (the override is already right the second time). `dispatch` printing `Spawned: 0` while the card is `running` means the daemon won the claim, not that the dispatch failed.

**A pin the provider rejects turns into a silent provider switch, not a failed run.** A non-retryable 400 on the pinned model (e.g. «Model <id> isn't included in <plan>») makes the profile's fallback chain activate another provider's credential pool and continue: `agent.log` logs `Fallback activated: <model> → <model> (<other provider>)` and the `API call #` lines carry `provider=<other>` while the card still shows the approved `model_override`/`provider_override` — the worker looks healthy and runs on an unapproved provider. Always read `provider=` on the `API call #` line, not only `model=`; on a mismatch reclaim, pick an id the approved provider actually serves (the provider's own error names the plan; a sibling id such as `<family>-vN.1-flash` is usually inside it), `set-model`, re-dispatch, and tell the owner which id replaced the requested one and why. A model listed in `provider_models_cache.json` (or in `/models`) can still be refused by the account's plan — the live 400 is the authority, the cache is only a hint.
**`410 ModelDeprecated` is the same class with a named successor.** The provider answers e.g. «Model <id> has been deprecated. Use <new-id> instead.» — the fallback chain activates the profile's fallback provider silently while the card still shows the approved pin. The replacement id in that error is the one to pin on the same provider: `reclaim` → `block <id> needs_input "<why>"` → `set-model <id> <new-id> --provider <same>` → `unblock` → `dispatch`, then tell the owner which id replaced the requested one and why. A deprecated id can still be listed in `provider_models_cache.json` — the live 410 is the authority.
**Several cards of one profile run concurrently — an unfiltered `tail` of `agent.log` mixes their sessions.** Anchor on the `conversation turn: session=local-… … msg='# Kanban task <id>: …'` line of YOUR card, take its session id, and read only that session's `API call #` / `Fallback activated` lines. The last few API-call lines unfiltered belong to another card's worker and show its model (or its fallback), which reads like your pin or your fallback when neither ran.
- the user approves it as the profile's new default → patch the profile's `config.yaml`
  (`model.provider` / `model.default`) — and say explicitly that this changes every
  project of that profile. A fallback-only change edits the `fallback_providers` list
  (each entry `provider`/`model`) instead of the primary keys — the primary stays put,
  so this is narrower than a default change and affects only failover.
- **Reasoning effort is not part of the kanban pin.** `create --model/--provider` (and `set-model`) carry no effort; a per-wave effort request («архитектор — Xhigh») is set in the executor profile's `config.yaml` under `agent.reasoning_effort` (valid values include `xhigh`). The patch is GLOBAL to the profile — every project of it — so state it to the owner and note the revert to the previous value after the wave unless told to keep it; record the effort in the approved-map entry of the task body, because the card's `model_override` field will not show it.

**A `running` worker may be limping on a degraded provider — verify it is actually working before deciding to wait.** Detection, cheapest first: (1) the task's target file mtime is far older than the worker's elapsed time (no edits despite an hour of "running"); (2) the worker process's CPU time is near zero and static across a short interval (sleeping, not computing); (3) the assignee profile's `logs/agent.log` shows API calls with multi-hundred-second latency and repeated identical retries, and `logs/errors.log` shows the same signature per call. A degraded provider often fails as stalled streams killed by a stale timeout and retried forever — the card reads `running`, the diff never grows. Treatment: confirm the degradation from the log evidence, `reclaim`, ask the partner for a fallback, `set-model` the per-task pin, dispatch, then verify the new run in `agent.log` (latency should drop to seconds; the new session id must appear). Do not let a limping run "wait it out": a full day of stale retries can produce zero edits and a bloated context that makes the next attempt slower. **A single stale-stream retry is not a dead provider:** the worker log shows `Stream stale for 180s (threshold 180s) — no chunks received` then `Stream drop on attempt 1/3 — retrying` and the run continues with new `API call #` lines — do not reclaim on the first stall; the progress signal is the rising API-call count and tool events, and reclaim only after repeated stalls with no new calls across several minutes.

**Recovery when the block already landed:** get explicit approval → apply the model
(per-task `set-model`, or patch the profile config when the user chose that) → record
the approved map in the task body via `kanban_comment` → `kanban_unblock`. Do not
recreate the task: the blocked card carries the context, and the supervisor re-checks
it on unblock.

**Mid-run chat-model switch ≠ gate change.** The chat can silently move to another
model/provider (a system notice arrives); the gate map approved for the WAVE stays
what the user approved — do not re-derive executor models from the new chat model,
and do not re-run the gate for running cards. The gate binds executor profiles to a
map the user approved for the wave; the chat model is not part of that map.

