"""Undoes the demo changes and archives plans deployed from Bytebase. Migrations in migrations/ stay applied."""
import glob, subprocess
from bb import *

INSTANCE = "instances/demo-postgres"
c = Client(ADMIN)
MERGED = {os.path.basename(f).split("_")[0] for f in glob.glob(f"{HERE}/../migrations/*.sql")}
undo = ["ALTER TABLE IF EXISTS line_items DROP COLUMN IF EXISTS account_id",
        "UPDATE line_items SET amount_cents = 100 + id % 9000 WHERE amount_cents <> 100 + id % 9000"]
if "20261217130000" not in MERGED:
    undo.append("DROP INDEX IF EXISTS index_line_items_on_invoice_id")
for db in c.call("GET", f"{INSTANCE}/databases?pageSize=100")["databases"]:
    name = db["name"].split("/")[-1]
    if db.get("project") != "projects/billing":
        continue
    subprocess.run(["docker", "exec", "-e", "PGOPTIONS=-c client_min_messages=warning", "bytebase-change-demo-postgres-1", "psql", "-qU", "postgres", "-v", "ON_ERROR_STOP=1", "-d", name,
                    *(arg for sql in undo for arg in ("-c", sql))], check=True)
    for revision in c.call("GET", f"{db['name']}/revisions?pageSize=100").get("revisions", []):
        if revision.get("version") not in MERGED:
            c.call("DELETE", revision["name"])
    c.call("POST", f"{db['name']}:sync", {})
    print("reset", name)

for plan in c.call("GET", "projects/billing/plans?pageSize=100").get("plans", []):
    from_github = any(spec.get("changeDatabaseConfig", {}).get("release") for spec in plan.get("specs", []))
    if plan.get("state") == "ACTIVE" and plan.get("hasRollout") and not from_github:
        c.call("PATCH", f"{plan['name']}?updateMask=state", {"name": plan["name"], "state": "DELETED"})
        print("archived", plan["name"])
