# Database migrations

Use this guide for schema changes, data transformations, indexes or database upgrades. Identify the engine and its support for transactional DDL. Unless authorized to change the live database, work on a copy only.

1. Confirm the target database, migration version, foreign keys, uniqueness constraints, nullability and concurrent write windows. Back up a consistent snapshot and test restoring it. Record baseline row counts and stable primary key mappings.
2. Extend the schema compatibly, backfill in batches, reconcile the data and then switch over. Mark migration versions so the procedure can be rerun. Test reads and writes from older clients. For large tables, assess lock waits, available disk space and recovery after interruption.
3. Interrupt the migration on an isolated copy and verify schema and data consistency after rollback. Where transactional rollback is unavailable, test restoration or a forward fix. Never default to dropping tables or overwriting the source database.
4. Verify migrated records, constraints, foreign keys, critical queries and repeat execution. Stop the switch if records go missing, mappings differ, lock waits exceed the budget or recovery fails.

Report applicable versions, migration steps, values checked before and after the change, recovery evidence and operations awaiting authorization. Decide on irreversible cleanup separately.
