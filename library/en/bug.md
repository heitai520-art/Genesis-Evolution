# Bug fixes

Use this guide when expected and actual behavior differ. If the requirement changed, establish the new contract before classifying past behavior as a defect.

1. Check the version, call path and input. Isolate the smallest failing case and note whether it fails consistently or intermittently. If you cannot reproduce it, narrow the search with logs and counterevidence. Label hypotheses clearly.
2. Save an assertion that distinguishes correct behavior from the defect. Trace the input, transformations, state changes and output to find the first divergence. Use a nearby passing case to rule out environmental causes.
3. Fix that divergence within your assigned files. Preserve public interfaces, existing edits and error semantics. Never make a test pass by swallowing exceptions, changing assertions or disabling validation.
4. Rerun the original failure, boundary cases, normal cases and dependent callers. For stateful defects, repeat the operation and check that no extra writes occur.

Report the reproduction command, root cause, confidence, affected scope and evidence from before and after the fix. If writing is unsafe, identify the fault and propose a minimal patch.
