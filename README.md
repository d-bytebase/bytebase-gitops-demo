# Database changes by pull request

One change, rolled out to one staging, four sandbox and one production Postgres database.

1. A pull request with a file in `migrations/` gets a Bytebase SQL review against production.
2. Merging it deploys staging, then the sandboxes.
3. Production waits for approval in GitHub.

`local/` starts Bytebase 3.26.0 and the demo databases with Docker.
