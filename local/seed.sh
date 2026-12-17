#!/bin/bash
# Creates one staging, four sandbox and one production database with the same schema.
set -euo pipefail
seed() {
  psql -v ON_ERROR_STOP=1 -U postgres -c "CREATE DATABASE $1"
  psql -v ON_ERROR_STOP=1 -U postgres -d "$1" <<SQL
CREATE TABLE accounts (id bigserial PRIMARY KEY, name text NOT NULL);
CREATE TABLE invoices (id bigserial PRIMARY KEY, account_id bigint NOT NULL REFERENCES accounts (id), created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE line_items (id bigserial PRIMARY KEY, invoice_id bigint NOT NULL REFERENCES invoices (id), description text NOT NULL, amount_cents bigint NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
INSERT INTO accounts (name) SELECT 'Account ' || n FROM generate_series(1, 50) n;
INSERT INTO invoices (account_id) SELECT 1 + n % 50 FROM generate_series(1, 1000) n;
INSERT INTO line_items (invoice_id, description, amount_cents) SELECT 1 + n % 1000, 'Item ' || n, 100 + n % 9000 FROM generate_series(1, $2) n;
ANALYZE;
SQL
}
seed app_staging 5000
for name in acme globex initech umbrella; do seed "sandbox_$name" 2000; done
seed app_prod 500000
