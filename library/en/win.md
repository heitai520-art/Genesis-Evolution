# Windows maintenance

Use this guide to diagnose Windows paths, encoding, dependencies and local services. Distinguish user settings from system settings and temporary changes from persistent configuration.

1. Use read-only checks to confirm the actual PowerShell version, working directory, executable locations, architecture, exit codes and required permissions. Extract only relevant errors. Avoid exporting credentials or the entire environment.
2. Use full command names and LiteralPath. Check absolute paths, Chinese characters, spaces, square brackets, encoding and line endings. Stop and investigate junctions, links and targets outside the authorized scope. Never build commands by concatenating strings.
3. Reproduce the issue first in a temporary directory or with process-scoped variables. Before changing configuration, back it up and record hashes. Write a temporary file in the same directory and validate it before replacement. Never elevate privileges or change the registry, system PATH, services or startup entries without authorization.
4. Verify the result from a new process. Check original file hashes and rollback results. Distinguish what you verified in the current session, after signing in again and after a reboot. Limit cleanup to verified temporary targets you created.

Report the cause, minimal change, affected scope, exit codes and recovery steps. Retain diagnostic results if you lack permissions.
