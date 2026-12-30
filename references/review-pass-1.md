### Pass 1: "Does it work at all?" (The Consumer Test)

For every public function, method, and interface:

1. **Call it mentally with the most basic input.** Trace the execution path line by line. Does it return what the signature promises?
   - *Real bug this catches*: `GetTraceID()` returned `[16]byte` instead of `string`. Every caller used `fmt.Sprintf("%s", ...)` and got garbage output.

2. **Read the return type. Then read what the function actually returns.** Are they the same semantic thing?
   - *Real bug this catches*: `DoWithContextAndResponse` promised to return `StatusError` on non-2xx, but returned an unmarshal error instead when the error body was invalid JSON.

3. **Check every configuration field.** Is it actually read somewhere? Trace the field from struct definition to point of use.
   - *Real bug this catches*: `CircuitBreaker` and `Backoff` fields in `ClientSettings` were stored in `clientImpl` but never passed to any execution path. They were dead code.

4. **For string composition (URLs, DSNs, queries, paths):** Are user-provided values escaped/encoded for the target format?
   - *Real bug this catches*: `DSN()` interpolated password directly into a URL string without `url.PathEscape()`. Passwords with `@` or `:` broke the connection string.

5. **Check the function's error contract.** What does the godoc/comment say happens on error? Does the code actually do that?
   - *Real bug this catches*: `InTransaction` documented that it returns the function's error, but silently discarded the rollback error with `_ = tx.Rollback(ctx)`.

---
### JVM (Java / Kotlin)

- **J5 [Pass 1]** For entities and data classes used in `Set`/`Map` or compared: do `equals`/`hashCode` honor their contract? Do they depend on mutable or lazily-initialized fields (JPA proxies break `data class` equality)?
  - *Typical failure*: An entity added to a `HashSet` before persist is not found after persist because the generated ID changed its hash.
- **J8 [Pass 1]** For money and time: is `double`/`float` used for amounts (use `BigDecimal` — and compare with `compareTo`, not `equals`)? Is `LocalDateTime` used where an absolute instant is required (`Instant`/`OffsetDateTime`)?
  - *Typical failure*: `BigDecimal("1.0").equals(BigDecimal("1.00"))` is false — deduplication by amount silently fails.

### Node.js / TypeScript / JavaScript

- **N5 [Pass 1]** For methods passed as callbacks: is `this` binding preserved (`bind`, arrow, or wrapper)?
  - *Typical failure*: `map(service.process)` detaches `this`; every property access inside `process` reads `undefined`.

### Python

- **P1 [Pass 1]** For every function signature: are mutable default arguments used (`def f(x, acc=[])`)? The default is evaluated once and shared across all calls.
  - *Typical failure*: A list default accumulates entries across requests; responses grow with every call.
- **P5 [Pass 1]** For closures created in loops: do they capture the loop variable late-bound? Is `is` used where `==` is meant (identity vs equality — small-int/string interning makes it *sometimes* work)?
  - *Typical failure*: Callbacks registered in a loop all fire with the last iteration's value.
