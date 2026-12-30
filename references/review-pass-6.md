### Pass 6: "Is it secure?" (The Security Test)

23. **Injection in queries or commands.** Is any user input interpolated directly into queries (SQL, MongoDB, LDAP) or system commands without sanitization or parameterization?
    - *Real bug this catches*: A search filter concatenated `{"name": "$userInput"}` directly into a MongoDB query. Input `{"$gt": ""}` returned all records.

24. **Sensitive data exposure in logs or responses.** Are tokens, passwords, PII, or internal system data being logged? Do error responses expose stack traces, internal paths, or implementation details?
    - *Real bug this catches*: A handler logged the full request including the `Authorization` header. User tokens appeared in CloudWatch.

25. **Hardcoded secrets in source code.** Are there literal API keys, passwords, tokens, or connection strings in the source code? Are insecure default values used for secrets?
    - *Real bug this catches*: `val apiKey = "sk-prod-abc123..."` remained in code after a debugging session. The secret was exposed when pushed to the repository.

26. **Unsafe deserialization.** Is external input deserialized without type restrictions? Does the deserializer allow instantiation of arbitrary classes?
    - *Real bug this catches*: Jackson with `enableDefaultTyping()` allowed an attacker to instantiate arbitrary classes by sending a JSON payload with `@class` — Remote Code Execution.

27. **Input validation at system boundaries.** Do public endpoints validate type, length, range, and format of inputs? Is data from external services trusted blindly?
    - *Real bug this catches*: A `quantity` field accepted negative values. A user passed `-1000` and generated a credit in their account.

28. **Path traversal.** Does any file operation use paths constructed with user input without canonicalization?
    - *Real bug this catches*: A download endpoint built the path as `"/files/$fileName"`. Input `"../../etc/passwd"` exposed system files.

29. **SSRF (Server-Side Request Forgery).** Is any URL constructed or redirected based on user input without destination validation?
    - *Real bug this catches*: A "preview" endpoint accepted a URL for fetching. Input `"http://169.254.169.254/latest/meta-data/"` exposed AWS credentials from instance metadata.

30. **Internal APIs exposed through public interfaces.** Does the public interface expose types, exceptions, or abstractions from internal libraries (drivers, frameworks) that should be encapsulated?
    - *Real bug this catches*: An endpoint returned `MongoWriteException` directly to the client, exposing the collection structure and indexes.

31. **Cryptographic failures.** Are weak algorithms used (MD5, SHA1 for password hashing), predictable random (`java.util.Random` instead of `SecureRandom`), or TLS verifications disabled?
    - *Real bug this catches*: `Random().nextInt()` was used to generate password reset tokens. An attacker predicted the next token within 2^16 attempts.

If the plan step or outcome card declares a **Defensive contract** (Validates / Fails with / Invariants) for a reviewed symbol, check the code against it: a declared validation, error or invariant that the code does not implement is a finding.

**Pass 6 (Security):**
- **DP1** Inputs crossing a trust boundary are validated for presence, type, range, length and format. *Overlaps item 27 and N6 — item 27 is authoritative; add only boundaries it does not name (files, environment, configuration, responses from external services).*
- **DP6** Defaults are the safe choice; unknown enum values and unexpected states are rejected, not passed through. *Overlaps item 31 for TLS — add only non-crypto defaults (authorization fallthrough, permissive `default:` branches, unknown enum handling).*
- **DP9** No secrets or PII in error messages or logs. *Overlaps item 24 — item 24 is authoritative; add only secrets carried inside error messages and `toString()`/`repr` of credential types.*

Baseline findings go through the Final Gate like any other: per the baseline's *Anti-paranoia* section, a missing check is a finding only when you can name a concrete input or state, reachable from a trust boundary, that produces wrong behavior. Absence of re-validation between internal components that receive validated values is never a finding.
