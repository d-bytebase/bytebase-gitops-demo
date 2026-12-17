"""Configures Bytebase for the demo. Safe to rerun. Groups and approval need an Enterprise license."""
import base64
import os
import sys
from bb import *

PROJECT = "projects/billing"
INSTANCE = "instances/demo-postgres"
ENVIRONMENTS = [("staging", "Staging"), ("sandbox", "Sandbox"), ("prod", "Production")]
MISSING = (400, 404)

c = Client(ADMIN)
workspace = c.call("GET", "actuator/info")["workspace"]

# Environments, in deploy order. Staging and sandbox deploy on their own; production waits for a click.
c.call("PATCH", "settings/ENVIRONMENT?updateMask=value.environment", {
    "name": "settings/ENVIRONMENT",
    "value": {"environment": {"environments": [{"id": i, "title": t} for i, t in ENVIRONMENTS]}}})
for env, _ in ENVIRONMENTS:
    c.call("PATCH", f"environments/{env}/policies/rollout_policy?allowMissing=true&updateMask=rollout_policy", {
        "name": f"environments/{env}/policies/rollout_policy", "type": "ROLLOUT_POLICY", "enforce": True,
        "rolloutPolicy": {"automatic": env != "prod"}})

# People.
for email, title in ((DEV, "Dev"), (DBA, "DBA")):
    if "error" in c.call("GET", f"users/{email}", ok=MISSING):
        c.call("POST", "users", {"email": email, "title": title, "password": ENV["DEMO_PASSWORD"]})
c.call("PATCH", "settings/WORKSPACE_PROFILE?updateMask=value.workspace_profile.external_url", {
    "name": "settings/WORKSPACE_PROFILE", "value": {"workspaceProfile": {"externalUrl": ENV["BYTEBASE_URL"]}}})

# Project: only approved changes with a clean review roll out.
project = {"name": PROJECT, "title": "Billing", "requireIssueApproval": True, "requirePlanCheckNoError": True,
           "enforceSqlReview": True, "allowSelfApproval": False}
if "error" in c.call("GET", PROJECT, ok=MISSING):
    c.call("POST", "projects?projectId=billing", project)
c.call("PATCH", f"{PROJECT}?updateMask=require_issue_approval,require_plan_check_no_error,enforce_sql_review,allow_self_approval", project)

# Roles.
def grant(resource, bindings):
    policy = c.call("GET", f"{resource}:getIamPolicy")
    have = {b["role"]: set(b.get("members", [])) for b in policy.get("bindings", [])}
    for role, member in bindings:
        have.setdefault(role, set()).add(member)
    c.call("POST", f"{resource}:setIamPolicy", {
        "policy": {"bindings": [{"role": r, "members": sorted(m)} for r, m in have.items()]}, "etag": policy.get("etag", "")})
grant(workspace, [("roles/workspaceDBA", f"user:{DBA}"), ("roles/workspaceMember", f"user:{DEV}")])
grant(PROJECT, [("roles/projectOwner", f"user:{ADMIN}"), ("roles/projectDeveloper", f"user:{DEV}")])

# Database server and databases.
if "error" in c.call("GET", INSTANCE, ok=MISSING):
    c.call("POST", "instances?instanceId=demo-postgres", {
        "title": "Demo Postgres", "engine": "POSTGRES",
        "dataSources": [{"id": "admin", "type": "ADMIN", "host": "postgres", "port": "5432",
                         "username": "postgres", "password": ENV["PG_PASSWORD"]}]})
c.call("POST", f"{INSTANCE}:sync", {"enableFullSync": True})
for db in c.call("GET", f"{INSTANCE}/databases?pageSize=100").get("databases", []):
    short = db["name"].split("/")[-1]
    env = {"app_staging": "staging", "app_prod": "prod"}.get(short) or ("sandbox" if short.startswith("sandbox_") else None)
    if env:
        c.call("PATCH", f"{db['name']}?updateMask=project,environment", {
            "name": db["name"], "project": PROJECT, "environment": f"environments/{env}"})

# SQL review: the three rules the demo shows.
review = {"name": "reviewConfigs/billing", "title": "Billing review", "enabled": True, "rules": [
    {"type": "STATEMENT_ADD_FOREIGN_KEY_NOT_VALID", "level": "ERROR", "engine": "POSTGRES"},
    {"type": "INDEX_CREATE_CONCURRENTLY", "level": "ERROR", "engine": "POSTGRES"},
    {"type": "STATEMENT_AFFECTED_ROW_LIMIT", "level": "WARNING", "engine": "POSTGRES", "numberPayload": {"number": 1000}}]}
if "error" in c.call("GET", review["name"], ok=MISSING):
    c.call("POST", "reviewConfigs", review)
c.call("PATCH", f"{review['name']}?updateMask=rules,enabled", review)
c.call("PATCH", f"{PROJECT}/policies/tag?allowMissing=true&updateMask=tag_policy", {
    "name": f"{PROJECT}/policies/tag", "type": "TAG", "enforce": True,
    "tagPolicy": {"tags": {"bb.tag.review_config": review["name"]}}})

# GitHub Actions signs in as this identity with its own token, so the repository holds no secret.
identity = "github@billing.workload.bytebase.com"
if "error" in c.call("GET", f"workloadIdentities/{identity}", ok=MISSING):
    c.call("POST", f"{PROJECT}/workloadIdentities?workloadIdentityId=github", {
        "title": "GitHub Actions", "workloadIdentityConfig": {
            "providerType": "GITHUB", "issuerUrl": "https://token.actions.githubusercontent.com",
            "allowedAudiences": ["bytebase"], "subjectPattern": "repo:d-bytebase/bytebase-gitops-demo:*"}})
grant(PROJECT, [("roles/gitopsServiceAgent", f"workloadIdentity:{identity}")])

plan = c.call("GET", "subscription")["plan"]
if plan != "ENTERPRISE":
    sys.exit(f"Base setup done. Plan is {plan}: add an Enterprise license, then rerun for the group and approval rule.")

# The demo URL is public while the tunnel runs, so nobody can sign themselves up.
c.call("PATCH", "settings/WORKSPACE_PROFILE?updateMask=value.workspace_profile.disallow_signup", {
    "name": "settings/WORKSPACE_PROFILE", "value": {"workspaceProfile": {"disallowSignup": True}}})

c.call("PATCH", f"{INSTANCE}?updateMask=activation", {"name": INSTANCE, "activation": True})

# Workspace logo, if local/state/logo.png exists.
if os.path.exists(f"{HERE}/state/logo.png"):
    logo = "data:image/png;base64," + base64.b64encode(open(f"{HERE}/state/logo.png", "rb").read()).decode()
    c.call("PATCH", workspace, {"workspace": {"name": workspace, "logo": logo}, "updateMask": "logo"})

# One group across all three environments. New sandbox databases join it by name.
group = {"name": f"{PROJECT}/databaseGroups/all-tenants", "title": "All tenants", "databaseExpr": {
    "expression": 'resource.database_name.startsWith("sandbox_") || resource.database_name.startsWith("app_")'}}
if "error" in c.call("GET", group["name"], ok=MISSING):
    c.call("POST", f"{PROJECT}/databaseGroups?databaseGroupId=all-tenants", group)

# Changes that reach production need a DBA.
c.call("PATCH", "settings/WORKSPACE_APPROVAL?updateMask=value.workspace_approval", {
    "name": "settings/WORKSPACE_APPROVAL", "value": {"workspaceApproval": {"rules": [{
        "source": "CHANGE_DATABASE", "condition": {"expression": 'resource.environment_id == "prod"'},
        "template": {"title": "Production change", "description": "A DBA approves changes that reach production.",
                     "flow": {"roles": ["roles/workspaceDBA"]}}}]}}})
print("Setup done.")
