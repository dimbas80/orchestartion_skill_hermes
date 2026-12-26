# Measurement gates: tuning questions decided by numbers

When the open question of a wave is "should this threshold/parameter change?"
(latency vs robustness, sensitivity vs false positives, timeout vs truncation),
neither the plan nor the owner's taste should decide — live data does.

## Recipe

1. **Log-only instrumentation card.** Record at the decision site: the value the
decision compares against, the real margin observed this time, and what the
alternative parameter WOULD have done — plus which branch actually fired. No
behavior change, no threshold edit in this card; an offline test pins the log
line format. Keep the counterfactual criterion derived from the code's own
comment/contract ("a threshold T <= observed max would have cut this phrase"),
and when the metric's semantics are ambiguous, read the instrumentation site
first — a wrong reading of what is being measured produces confident nonsense.

2. **Deploy is the owner's gate, and the evidence must come from the new build.**
Before trusting any live rows, checksum the remote deployed file against repo
HEAD: absence of instrumentation lines on an old build reads as "no events"
when it is "no instrumentation".

3. **Compute the decision stats in the sandbox with code, never by eyeballing
log lines.** Per row: would the candidate value have broken this case, and what
saving does it give when it does not. Aggregate: share of cases broken vs
average gain.

4. **Put the numbers next to the cheapest alternative before deciding.** A
component swap or pipeline change often buys the same wait with no breakage
risk; a threshold that risks breaking a large share of cases to save a fraction
of a second is refused because the measured cost exceeds the measured gain —
state it that way, not as a policy invocation.

5. **Instrumentation data carries independent findings — report them as
separate cards.** A log-only card routinely surfaces adjacent defects (a window
exhausting mid-sentence, empty false triggers burning the full window). Those
are usually cheaper wins than the original question; never bury them in the
measurement verdict.

## A switch is a flag only when every documented source reaches the decision site

Before flipping an engine/feature flag live, trace the read path end-to-end: a
value loaded from the env FILE into a dict (not `os.environ`) never reaches an
`os.environ.get()` at the decision site, and a unit file without
`Environment=`/`EnvironmentFile=` passes nothing. A "rollback by configuration
only" promise is fiction until each documented source (.env file, unit
environment) is verified to arrive where the decision is made.

## Benchmark input fidelity

A harness comparing two engines/drivers must feed them the SAME signal the
production path feeds — preprocessing included (filters, gain, resampling).
Check the call chain in both code paths before trusting the numbers: a harness
that skips production cleaning compares a pipeline that does not exist, and a
"better engine" verdict taken there can reverse on the real tract. State in the
report which signal the harness delivers vs what the service delivers.

## Live labelled test set (recordings, not mocks)

Accuracy-style benchmarks (WER and friends) need recordings from the real
device/room, not only synthesis — usually stated in the project's spec.

1. Prompt loop: the device's own TTS speaks each phrase, the mic records the
   user repeating it (fixed seconds per phrase, ~1 s gap after the prompt so its
   tail does not leak into the capture); refs go to `refs.tsv` as
   `<stem>\t<text>` so both engines run on identical input.
   Concrete capture on PipeWire: `pw-record --rate 16000 --channels 1
   --target <source> <file>.wav` writes a proper wav container. Do not reach for
   `parec`: it is `pacat` underneath and cannot produce a container — any file
   extension gives `Unknown file format <path>`, `--file-format=wav` is rejected
   (it takes a sample format), and a stdout redirect flushes 0 bytes when killed.
   The prompt/capture specifics (TTS engine, phrase list, recording script)
   are project-local — keep them in the project's docs/tools, not in this
   skill.
2. Stop the service around the session: a live wake detector reacts to speech
   (and can execute actions) — recording with it running corrupts both the data
   and the room state.
3. Calibrate on 1–3 phrases first: print each file's RMS and flag quiet
   captures (below the service's own speech threshold) before spending the
   whole session.
4. Keep wavs + refs together as the set; rerun both engines through the same
   harness afterwards and compare WER/latency/RAM in one table.
5. When BOTH engines lose the SAME leading words on the same files, suspect
   capture-start clipping (the attack cut by the recording start), not engine
   quality. Report relative WER as the verdict and name the artifact explicitly —
   otherwise every engine looks worse than it is and the inflated absolute WER
   gets quoted to the owner as fact.

## Outcome shape

Report to the owner: the measured table (candidate value → share broken →
saving), the verdict, and the single next step that the numbers justify
(benchmark, component swap, or accepted "do not touch"). "The numbers say no"
with the table behind it closes the question; a re-tuned constant without the
table reopens it.
