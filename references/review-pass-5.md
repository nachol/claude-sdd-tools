### Pass 5: "Does it integrate correctly?" (The Wiring Test)

19. **For middleware chains:** Is the ordering correct? Does each middleware have the context/data it needs from the ones before it?
    - *Real bug this catches*: Request logging middleware ran before APM middleware. Since APM injects trace IDs into context, the logger produced empty trace IDs.

20. **For sync.Pool usage:** Does the pool's lifecycle make sense? Are objects actually returned? Does the caller still hold references to the returned object?
    - *Real bug this catches*: `MarshalToBytes` used a `sync.Pool` for byte buffers, but the function returned `pool.Get().([]byte)` directly — the caller held the reference forever, so buffers were never returned.

21. **For builders/constructors with defaults:** Are the defaults applied? Are they sensible? Can the user override them?
    - *Real bug this catches*: `NewWithSettings` created default circuit breaker and backoff even when the caller explicitly didn't configure them, silently activating resilience layers.

22. **For functions that normalize input (trim, lowercase, split):** Is normalization applied consistently?
    - *Real bug this catches*: `GetArray` split on comma but didn't trim whitespace. `"a, b, c"` returned `["a", " b", " c"]`.

### JVM (Java / Kotlin)

- **J2 [Pass 5]** For every `@Transactional` method: is it invoked from within the same class (self-invocation bypasses the proxy — no transaction)? Is it `private` or `final` (silently not proxied)? Does it expect rollback on a checked exception (default is rollback on unchecked only)?
  - *Typical failure*: A service method calls its own `@Transactional` sibling directly; writes execute without a transaction and partial state persists on failure.

### Node.js / TypeScript / JavaScript

- **N4 [Pass 5]** For Express-style async handlers/middleware: does a thrown error or rejection reach the error middleware (`next(err)` or an async wrapper)? Express 4 does not catch async errors natively.
  - *Typical failure*: An async handler throws; the request hangs until the client times out and the error is never logged.
