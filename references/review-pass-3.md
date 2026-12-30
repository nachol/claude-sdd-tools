### Pass 3: "Does it handle errors and edge cases?" (The Robustness Test)

9. **For every error return:** Is it checked? Is it propagated? Is it swallowed with `_`? Every `_ = someCall()` is a finding unless explicitly justified.
   - *Real bug this catches*: `CompressWithGzip` ignored `gzip.Writer.Close()` error. `Close()` writes the gzip footer — ignoring it produces silently truncated output.

10. **For every function that receives a slice or collection:** What happens when it's empty? What happens when elements are heterogeneous?
    - *Real bug this catches*: `decodeDataToBytesList` panicked on empty slice (index out of range). It also assumed all elements were the same type (compressed or not) based on the first element.

11. **For every io.Reader, io.Closer, or resource:** Is it closed? Is it closed in the right place? Are defer closures in loops?
    - *Real bug this catches*: `decodeDataToBytesList` had gzip readers with `defer` inside a loop — only the last one was closed, leaking all others.

12. **For functions that create error wrappings:** Can the original error still be extracted with `errors.Is`/`errors.As`?
    - *Real bug this catches*: Wrapping with `fmt.Errorf("...: %v", err)` instead of `%w` breaks error unwrapping.

13. **For library code:** Does any path call `log.Fatal`, `log.Fatalf`, or `os.Exit`? A library must never kill the host process.
    - *Real bug this catches*: `createOtelAPM` called `log.Fatalf` when the OTLP exporter failed, killing the consumer's process instead of falling back gracefully.

---
### JVM (Java / Kotlin)

- **J1 [Pass 3]** For every JPA/Hibernate lazy relation: is it accessed outside the owning session/transaction, or inside a loop over a collection?
  - *Typical failure*: `LazyInitializationException` in the serialization layer, or an N+1 query storm — one query per element — that only surfaces under production data volumes.
- **J6 [Pass 3]** For Kotlin↔Java interop: are platform types (`String!`) from Java APIs dereferenced without null handling? Is `Optional.get()` called without `isPresent`?
  - *Typical failure*: A Java library returns null through a platform type; Kotlin code treats it as non-null and throws `NullPointerException` far from the source.
- **J7 [Pass 3]** For every stream, connection, or `ExecutorService`: is it released via try-with-resources / `use {}` / `shutdown()`?
  - *Typical failure*: An `ExecutorService` created per call is never shut down; threads accumulate until the process dies.

### Node.js / TypeScript / JavaScript

- **N1 [Pass 3]** For every promise-returning call: is it awaited or explicitly handled? Floating promises lose errors — and an unhandled rejection terminates the Node process (Node ≥ 15).
  - *Typical failure*: A fire-and-forget `saveAudit()` rejects on a transient DB error and crashes the whole service.
- **N3 [Pass 3]** For `await` inside loops: is sequential execution intended, or should it be `Promise.all` (bounded)? Conversely, is an unbounded `Promise.all` fanning out thousands of concurrent calls?
  - *Typical failure*: `Promise.all(items.map(fetch))` over 10k items exhausts sockets/DB pool connections.
- **N6 [Pass 3]** For TypeScript at system boundaries: do `as` casts or `!` assertions mask values that are actually null/undefined at runtime? Is external input typed but never validated (types erase at runtime)?
  - *Typical failure*: A request body cast `as OrderDTO` carries a missing field into business logic; the failure appears three layers deeper as an unrelated `undefined` error.

### Python

- **P3 [Pass 3]** For `async def` code: are blocking calls (`requests`, `time.sleep`, sync DB drivers) made inside coroutines? Is a coroutine called without `await` (it silently never runs)?
  - *Typical failure*: A missing `await` on `send_notification()` makes the call a no-op — no error, no notification, discovered weeks later.
- **P4 [Pass 3]** For exception handling: are there bare `except:` clauses swallowing everything (including `SystemExit`)? Is `raise NewError(...)` used without `from e`, losing the original cause?
  - *Typical failure*: A bare `except: pass` around a critical write hides the real failure; data loss is discovered downstream with no trace.
- **P6 [Pass 3]** For files, sessions, connections, and executors: are they managed with context managers (`with`) or explicitly closed on all paths?
  - *Typical failure*: A `requests.Session` created per call is never closed; sockets exhaust under sustained load.

If the plan step or outcome card declares a **Defensive contract** (Validates / Fails with / Invariants) for a reviewed symbol, check the code against it: a declared validation, error or invariant that the code does not implement is a finding.

**Pass 3 (Robustness):**
- **DP2** Violated preconditions/invariants fail fast at the point of violation (constructors reject invalid config; impossible states raise instead of silently defaulting).
- **DP3** Every failure mode of an exposed operation is a declared, distinguishable error; causes preserved. *Overlaps items 12 (unwrapping) and 30 (leaked internal types) — add only what they miss: undeclared failure modes vs. the Defensive contract.*
- **DP4** No swallowed errors. *Overlaps item 9 — add only empty catch blocks, catch-all without handling, and floating promises not covered by N1.*
- **DP5** External calls have timeouts; retries bounded with backoff; queues, buffers, payload sizes, collection growth and recursion bounded.
- **DP7** Every acquired resource is released on every exit path, including errors. *Overlaps item 11 and J7/P6 — add only resources they do not name (locks, goroutines/threads, subscriptions, timers).*
- **DP8** Inputs not mutated unless the contract says so; returned internals are copies or read-only views.
- **DP10** Debug-only assertions (`assert`, `console.assert`) are not used as input validation or error handling.

Baseline findings go through the Final Gate like any other: per the baseline's *Anti-paranoia* section, a missing check is a finding only when you can name a concrete input or state, reachable from a trust boundary, that produces wrong behavior. Absence of re-validation between internal components that receive validated values is never a finding.
