# Demo runbook

Sign in at http://localhost:8080 as `dev@example.com` or `dba@example.com`. The password is `DEMO_PASSWORD` in `local/.env`.

## Before the call

1. `local/start.sh` starts Bytebase, Postgres and the tunnel, and points GitHub at the tunnel. Keep the laptop awake.
2. `python3 local/reset.py` undoes earlier runs.
3. Open two browser profiles, one per user, and the open pull request.

## Part 1: change made in Bytebase

1. As dev: Billing > Plans > New Plan > Database Group > All tenants.
2. Paste and create:

   ```sql
   ALTER TABLE line_items ADD COLUMN account_id BIGINT;
   ALTER TABLE line_items ADD CONSTRAINT fk_line_items_account FOREIGN KEY (account_id) REFERENCES accounts (id);
   ```

3. Review flags the foreign key: it blocks reads and writes. "Ready for Review" is refused.
4. Edit, and end the second statement with `NOT VALID;`. Checks pass. Click "Ready for Review".
5. As dba: Review > Approve > Submit. Staging and the four sandboxes deploy on their own.
6. Production waits. Click "Run · Production".

### Data change, ready to approve

"Raise line items to the $2.00 minimum" is an update on production, already submitted by dev.

1. As dba: My Issues > open it. Click "P1" under Checks: the update touches about 5,000 rows, over the 1,000-row limit. This is a warning, so it does not block.
2. Review > Approve > Submit, then "Run · Production".

After it has run, the reset restores the data and archives the plan. Create it again as dev on `app_prod`:

```sql
UPDATE line_items SET amount_cents = 200 WHERE amount_cents < 200;
```

## Part 2: change made in GitHub

1. Show the open pull request. SQL review fails: the index would block writes.
2. Edit the file to `CREATE INDEX CONCURRENTLY ...`. The review passes.
3. Merge. Under Actions, the Deploy run shows staging, sandbox and production. Production waits.
4. Click "Review deployments", tick production, and approve. Each environment links to its plan in Bytebase.

The pull request is the approval here. Bytebase approval applies to changes made in Bytebase.

## After the call

`local/stop.sh` stops everything and keeps the data.

To repeat part 2, remove the merged migration from `main` with `[skip ci]` in the commit message, run the reset, and open a new pull request.
