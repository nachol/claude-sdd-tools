### Pass 4: "Is it safe for concurrent use?" (The Concurrency Test)

14. **If the language supports pointers:**, are they well-used? Use only pointers to structures that are going to be modified or that require being used as pointers due to language requirements and not simply out of habit or bad habit.
    - *Real bug this catches*: Pointers everywhere even when not necessary impact on performance.

14. **For every package-level variable:** Is access synchronized? Check both reads and writes.
    - *Real bug this catches*: `json.SetConfig` wrote to `DefaultConfig` without synchronization, racing against every concurrent `Marshal`/`Unmarshal` call.

15. **For every function that receives a pointer argument:** Does it mutate the pointed-to value? Could the caller be sharing it across goroutines?
    - *Real bug this catches*: `DoWithContext` mutated `*RequestOptions` fields when applying client defaults. Sharing the same opts across goroutines caused a data race.

16. **For every struct method that holds a lock:** Does the code path under the lock invoke callbacks or external code that might re-acquire the same lock?
    - *Real bug this catches*: `CallBackIterator` held `RLock` while invoking the user's callback. If the callback called `Set()` on the same shard, deadlock.

17. **For concurrent data structures:** Do ALL methods that access shared state hold the appropriate lock? Check every single method, not just the obvious ones.
    - *Real bug this catches*: `ShardMap.Clear()` replaced shard maps without lock. `ShardMap.IsEmpty()` read `shard.items` without lock.

18. **For test helpers shared across goroutines:** Are slice/map appends synchronized?
    - *Real bug this catches*: `TestAPM.StartServerSpan` appended to `Spans` slice without synchronization, causing races in parallel tests.

### JVM (Java / Kotlin)

- **J3 [Pass 4]** For every Spring singleton bean: does it hold mutable instance fields written per request/call?
  - *Typical failure*: A request-scoped value stored in a singleton field leaks across concurrent requests — user A sees user B's data.
- **J4 [Pass 4]** For Kotlin coroutines: is `runBlocking` used on a request/dispatcher thread? Is `GlobalScope` used instead of a structured scope? Are blocking calls made inside `Dispatchers.Default`?
  - *Typical failure*: `runBlocking` inside a Netty/WebFlux handler starves the event loop under load.

### Node.js / TypeScript / JavaScript

- **N2 [Pass 4]** For request paths: are synchronous APIs (`fs.*Sync`, sync crypto, `JSON.parse`/`stringify` of large payloads) called on the event loop?
  - *Typical failure*: One 20 MB `JSON.parse` blocks the event loop and every in-flight request times out at once.

### Python

- **P2 [Pass 4]** For module-level mutable state in web apps/workers: is it shared across threads (GIL does not make compound operations atomic) or assumed isolated across worker processes when it isn't (or vice versa)?
  - *Typical failure*: A module-level dict used as a cache is mutated concurrently by gunicorn threads; check-then-act races corrupt entries.
