# Automated testing

Use this guide to add tests, reproduce defects or verify acceptance criteria. For test-only requests, leave production source code unchanged.

1. Derive inputs, expected results, permitted side effects and prohibited side effects independently from the requirements. Start with the five most failure-prone scenarios, covering normal behavior, boundaries, errors, repeat execution and recovery.
2. Isolate directories, clocks, random sources and external services. Prefer temporary files and mock accounts. Never send requests to real customers. Fix the random seed and retain failing inputs.
3. Check that assertions fail on a faulty implementation or known bad sample, then run the correct version. Verify return values and persisted state in addition to the process exit code.
4. Run the test in isolation, then run the full suite. Change the order and rerun if needed. Distinguish assertion failures, missing prerequisites, timeouts, skipped tests and discovery failures. Never retry indefinitely or weaken assertions.

Report exact commands, environment, pass and failure counts, differences from expectations and untested branches. Omit successful cases when the user asks only for failures.
