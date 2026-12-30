### Pass 2: "Is it internally consistent?" (The Symmetry Test)

6. **Find pairs of similar functions.** Do they handle the same concerns the same way? List every pair and verify.
   - *Real bug this catches*: `ProcessHook` checked `skipTracingKey` context before tracing. `ProcessPipelineHook` did not. Same hook, same concern, different behavior.
   - *Real bug this catches*: `ProcessHook` called `span.ReportError(cmd.Err())`. `ProcessPipelineHook` did not report any errors to the span.

7. **Find all usages of a shared dependency within the package.** Are they using the same implementation?
   - *Real bug this catches*: `WriteJSON` used stdlib `encoding/json` while every other package used the library's `jsoniter` wrapper. Different serialization behavior.
   - *Real bug this catches*: `remote_config` used stdlib `log` for error logging while every other package used the library's `logger` package. Lost trace context.

8. **Check copy-paste artifacts.** When code was clearly duplicated, are the names/values correct in the copy?
   - *Real bug this catches*: `RefreshRemoteConfig` used span name `"replace_features"` instead of `"replace_remote_configs"` — a copy-paste from `RefreshFeatures`.
