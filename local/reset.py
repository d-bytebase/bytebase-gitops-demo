"""Undoes the demo changes in the databases, forgets applied versions, and archives old plans and releases."""
import subprocess
from bb import *

INSTANCE = "instances/demo-postgres"
c = Client(ADMIN)
for db in c.call("GET", f"{INSTANCE}/databases?pageSize=100")["databases"]:
    name = db["name"].split("/")[-1]
    if db.get("project") != "projects/billing":
        continue
    subprocess.run(["docker", "exec", "-e", "PGOPTIONS=-c client_min_messages=warning", "bytebase-change-demo-postgres-1", "psql", "-qU", "postgres", "-v", "ON_ERROR_STOP=1", "-d", name,
                    "-c", "ALTER TABLE IF EXISTS line_items DROP COLUMN IF EXISTS account_id",
                    "-c", "DROP INDEX IF EXISTS index_line_items_on_invoice_id"], check=True)
    for revision in c.call("GET", f"{db['name']}/revisions?pageSize=100").get("revisions", []):
        c.call("DELETE", revision["name"])
    c.call("POST", f"{db['name']}:sync", {})
    print("reset", name)

for plan in c.call("GET", "projects/billing/plans?pageSize=100").get("plans", []):
    if plan.get("state") == "ACTIVE":
        c.call("PATCH", f"{plan['name']}?updateMask=state", {"name": plan["name"], "state": "DELETED"})
        print("archived", plan["name"])
for release in c.call("GET", "projects/billing/releases?pageSize=100").get("releases", []):
    if release.get("state") != "DELETED":
        c.call("DELETE", release["name"])
        print("archived", release["name"])
