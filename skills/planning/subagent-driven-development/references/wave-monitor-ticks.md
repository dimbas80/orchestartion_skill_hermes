# Wave-monitor ticks — what to do when the cron job fires

A monitor delivery (`WAITING` / `WAVE COMPLETE` / a verdict line) is the START of the tick, not the answer. The job only diffs the output of a status script over a fixed id list; it knows nothing about cards created after it was armed, and it cannot see artifacts. Re-derive the state yourself, then report.

## Требование владельца в свободной формулировке — сначала первопричина, потом карточка

Баг-репорт в одну строку («при стирании не очищается поле X», «перезапись пишет не всё») не
превращается в карточку доске напрямую: сначала трёхшаговая диагностика — лог устройства на
живом железе (владелец кладёт в корень проекта, читаем из него HTTP-коды и строки), grep кода
на места вызова, воспроизведение против живого сервера curl'ом. Только после этого пишется
D-запись в fix-plan с ПРОВЕРЕННОЙ первопричиной, и карточка ссылается на неё, а не на
формулировку владельца. Формулировка владельца описывает симптом; карточка, написанная от
симптома, чинит не то (класс: «симптом vs его непроверенная предпосылка»). Тот же порядок и
для уточняющего вопроса владельца (см. subtype): сначала проба на живом сервере (до/после
регистрации поля), потом ответ с вердиктом и запись решения в fix-plan, и только потом —
дополнение бегущей карточки комментарием. Ответ на вопрос владельца, у которого на руках
живая система, стоит из проб, а не из чтения документации.

## Per-tick checklist

1. `date` — the gap since the last tick is often hours; a stamp in the report is what makes a stale reading obvious.
2. Run the status script by hand (`bash <profile>/scripts/status_wave-*.sh`). Then read the board directly and compare.
3. For every card the wave still owns: `status`, `worker_pid`, `last_heartbeat_at`, `claim_expires`, `completed_at`, `consecutive_failures`, `last_failure_error`.
4. Confirm nothing active sits OUTSIDE the script's id list (see «IDS staleness»).
5. For each card that went `done` since the last tick: artifacts (`workflows/<id>/`), commit message, `git show --stat`, version macro, `git status` — see «Closure by artifact».
6. Only then report: what moved, what is running with fresh heartbeat, what needs the owner.

## Reading the board without flooding context

Board DB: `~/.hermes/kanban/boards/<slug>/kanban.db` (sqlite; there is also a global `~/.hermes/kanban.db` for the default board — pick by slug). Useful tables: `tasks`, `task_links` (columns are `parent_id`/`child_id` — a guessed `parent`/`child` raises `no such column`), `task_runs`, `task_events`, `task_comments`.

- Select only the columns you need and print them compactly; `tasks.body` is huge and drags the whole spec into context.
- `hermes kanban --board <slug> list --json` is the CLI equivalent; the DB read is faster for repeated per-tick checks and gives run/heartbeat fields the list view hides.
- Timestamps are unix seconds in the DB; convert with `datetime.datetime.fromtimestamp(float(x)).strftime('%H:%M:%S')` before printing.

## Triage of a card that looks stuck

| Reads as | Reality check | Action |
|---|---|---|
| `running`, heartbeat within ~1 min, claim in the future | Working. Long cards are normal — a 5-item card ran 45+ min | none |
| `running`, heartbeat stale, claim expired, `worker_pid` set | Dead claim | `reclaim`, then re-dispatch or `block` with the reason |
| `running`, `worker_pid` NULL | Requoted/reclaimed, dispatcher will respawn | none |
| `running`, heartbeat fresh, claim valid, НО `workflows/<id>/` пуст много минут | Воркер жив, но крутится в петле отклоняемых tool-вызовов | смотреть `state.db` профиля (ниже) → `reclaim` → `block` → переписать тело → `unblock` → `dispatch` |
| card was `running`, now `todo`, `task_runs.status='reclaimed'`, event `reclaimed` with `prev_pid` | Deliberate re-serialization: the dispatcher pulled a worker that had started before its parent finished and re-linked it as a child | **Not a crash.** Leave it; `consecutive_failures=0` confirms |
| `todo` with all parents `done` | Dispatcher lag (tick cadence) or a missing edge | wait one tick; check `task_links` |

`heartbeat` present on a `todo` card is the residue of a reclaimed run, not evidence of life — read `status` first.

**«Running с живым heartbeat» ≠ работа идёт.** Heartbeat шлёт сам воркер-процесс, а не прогресс
задачи: воркер может часами повторять один и тот же вызов, который валидация отклоняет, —
статус `running`, тики идут, артефактов ноль. Первый признак — пустой `workflows/<id>/` при
`running` дольше обычного времени задачи. Проверка (без чтения всего транскрипта): id сессии
лежит в `~/.hermes/kanban/boards/<slug>/logs/<task>.log` (строка `Session: local-…`), а сами
сообщения — в sqlite `~/.hermes/profiles/<assignee>/state.db`, таблица `messages`
(`session_id`, `role`, `timestamp`, `content`, `tool_calls`): посчитать долю tool-ответов с
одной и той же ошибкой валидации (`missing required argument` и т.п.) и убедиться, что
содержимое не меняется. Лечение — НЕ ждать и НЕ надеяться, что «доработает»: `reclaim` →
`block <id> --kind needs_input "<причина>"` → дописать в тело карточки раздел «Продолжение
после рестарта»: одна строка факта (сколько раз и какой вызов отклонялся), прямой запрет
на эту форму вызова и конкретные рабочие инструменты (напр. `terminal` с `python3`/venv,
`read_file`, `write_file`) → `unblock` → `dispatch`. Свежий ран стартует с нуля и ничего не
наследует — без этого раздела он с большой вероятностью повторит тот же цикл. После
повторного dispatch через пару минут заглянуть в `messages` новой сессии и убедиться, что
пошли разные вызовы (read_file/search/terminal), а не тот же; если тот же — снова стоп,
а не второй dispatch.

## Monitor-IDS staleness (the expensive one)

The generator arms the job with the wave's id list at arm time. Waves grow: the architect appends a batch, the owner reports a defect, the dispatcher adds a rework card. Those ids never enter the armed list, and the monitor then announces `WAVE COMPLETE` with a card still open — which reads to the owner as "closed".

- Every tick: list the board's non-`done` cards for that wave and diff against the script's `IDS`. Mismatch → the monitor is lying, fix it before reporting.
- Fix: `disarm-all` first, then re-arm with the full id list (`wave-monitor.sh arm <every live id> …`) — the generator validates ids against the board and re-dry-runs the extractor, so a typo cannot silently match nothing. Arming without disarming leaves two jobs on one wave (see «Duplicate monitors»). Patching the `IDS = "…".split()` line in place works too — keep a `.bak` copy first, since the header says the file is generated.
- Re-arm per wave. A monitor left from the previous wave keeps reporting the previous wave's ids; the tick then looks healthy and says nothing about the live work.

## Duplicate monitors

Two jobs can point at the same wave (a re-arm that did not disarm the old one, or two dispatcher sessions). Symptom: the same tick arrives twice, and `cronjob list` shows two jobs whose `monitor_script` files are byte-identical (`diff`) and whose `last_output_hash` matches. Collapse to one — pause the newer job (`cronjob_manage pause <id>`), keep the older, and say in the report that a duplicate was folded, so the owner does not see it as a missing/extra wave.

## Review-coverage audit

A review card's body encodes which batches it checks; its dependency edges encode which batches it waits for. The two drift apart when a batch is added mid-wave and the dispatcher only adds the edge:

- For each review card: compare the batches named in its body with its `parents` in `task_links`. A parent that the body never mentions = that batch closes with no independent review — the exact shape that let a CRITICAL defect reach hardware in an earlier wave.
- While the card is still `todo`, fix the body in one call: write the new body to a file, `hermes kanban --board <slug> edit <id> --body "$(cat f.md)"` (worker reads the body at dispatch; no `--body-file` flag exists). Add the finding-specific checks, not a generic "also check the rest" line.
- Once the card is `running` the body is already read: put the gap into a comment on the card and open a separate review card for the uncovered batch (or accept that the reviewer may self-extend scope and verify that it did).

## Closure by artifact, not by status

`done` is the worker's claim. Per card that moved:

- `workflows/<id>/implementation-report.md` exists (plus `compile*.log`, `host-tests/` when the card demanded a compile gate).
- `git log --oneline -3` shows the commit with the message the card prescribed; `git show --stat` lists only files the card allowed to be touched.
- the version/constant the card required is actually bumped (`grep '#define VER' src/…`).
- `git status --short` — untracked new source files are usually the NEXT card's work in progress, not a gap; confirm they land in that card's own commit later, otherwise the wave ships a header nobody committed.
- A card's `result` column being empty and having no comments is normal when the report file is the contract — do not report "no report" from the DB alone; list the `workflows/<id>/` dir.
- Verdict lookup: the review file lives in the IMPLEMENTER's `workflows/<id>/`. When the monitor shows `verdict=NONE` for a done implementer card, look in the reviewer card's own `workflows/<id>/review.md` too — reviewers sometimes file it there despite the instruction.
- Владельцевское «ревью прошло» означает «ревью ЗАВЕРШИЛОСЬ», а не «PASS»: прогон закрывается и вердиктом CHANGES_REQUESTED. Прежде чем докладывать успех — вытащить последний вердикт-токен из review.md и прочитать блокирующие находки; «прошло» в речи владельца говорит о событии, не об исходе, и отчёт «готово» по такой фразе — это отчёт о чужом провале как о своём успехе.
- Вердикт CHANGES_REQUESTED не реализует себя сам: ревью-карточка закрывается со статусом done независимо от вердикта, и волна стоит, пока диспетчер не вернёт работу. Обязательные находки из review.md превращаются в действие на доске СРАЗУ: `reassign <impl-id> coder` + comment с находкой verbatim и планом правки (карточка в done не переоткрывается — см. board-ops). Если второй обязательный пункт ревью относится к ДРУГОЙ карточке волны (например, диагностическое логирование к coder-задаче, а ревью стоит за ней), правка едет с той задачей — дополнить её карточку комментарием и чек-лист ревьюера, а не заводить параллельную на те же файлы (серилизация родительской связью, не гонками).

## Closing the tick

- Wave closed (every card `done`, every review PASS, tree clean) → pause the job (`cronjob_manage pause <job_id>`) and report the integration summary: per-card commit, verdict with severity counts, and the findings that remain open for the owner.
- Wave still moving → one short report: who is running with what heartbeat/claim, what is queued and on which dependency, and the one thing the owner must decide if any. Do not re-explain the whole wave each tick.
- Owner decisions gathered along the way (doc corrigenda, stale README sections, artifacts living in `workflows/` that should move to `docs/`, empty `STATE.md`) are reported as a rolling list and re-surfaced once per tick, not repeated in full each time.
