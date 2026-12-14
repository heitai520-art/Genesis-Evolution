# Code review

Use this guide to review changes, contracts and production risks. Leave the code under review unchanged by default.

1. Establish the baseline and scope of changes. Trace upstream callers, downstream dependencies, input sources, write boundaries and system state after failure. Distinguish pre-existing issues from newly introduced ones.
2. Use concrete counterexamples to check nulls, repeated requests, concurrent overwrites, permission boundaries, cleanup after exceptions, data compatibility and exposure of sensitive information. Test only with isolated examples. Leave production data untouched.
3. For hot paths, assess how query counts, memory use and queues would change at ten times the load. State your assumptions. Report throughput figures only when measured.
4. Confirm that each trigger is reachable. Discard false positives already blocked upstream. Rank findings by impact and reproducibility, leading with up to five genuine issues.

For each finding, provide severity, file and line, triggering input, expected and actual behavior, impact, a minimal fix and a regression test suggestion. If there are no findings, report the scope reviewed and remaining blind spots.
