"""Puts the databases back to the start of the demo: no account_id, no index, no applied versions."""
import subprocess
from bb import *

INSTANCE = "instances/demo-postgres"
c = Client(ADMIN)
for db in c.call("GET", f"{INSTANCE}/databases?pageSize=100")["databases"]:
    name = db["name"].split("/")[-1]
    if db.get("project") != "projects/billing":
        continue
    subprocess.run(["docker", "exec", "-e", "PGOPTIONS=-c client_min_messages=warning", "bytebase-change-demo-postgres-1", "psql", "-qU", "postgres", "-v", "ON_ERROR_STOP=1", "-d", name,
                    "-c", "ALTER TABLE IF EXISTS line_items DROP COLUMN IF EXISTS account_id"], check=True)
    for revision in c.call("GET", f"{db['name']}/revisions?pageSize=100").get("revisions", []):
        c.call("DELETE", revision["name"])
    c.call("POST", f"{db['name']}:sync", {})
    print("reset", name)
