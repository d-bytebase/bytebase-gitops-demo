"""Minimal Bytebase API client for the demo scripts. Values come from local/.env."""
import json, os, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = dict(line.strip().split("=", 1) for line in open(f"{HERE}/.env") if "=" in line)
BASE = "http://localhost:8080/v1/"
ADMIN, DEV, DBA = "admin@example.com", "dev@example.com", "dba@example.com"


class Client:
    def __init__(self, email=None):
        self.token = None
        if email:
            self.token = self.call("POST", "auth/login", {"email": email, "password": ENV["DEMO_PASSWORD"]})["token"]

    def call(self, method, path, body=None, ok=()):
        req = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode())
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req) as res:
                return json.loads(res.read() or b"{}")
        except urllib.error.HTTPError as err:
            text = err.read().decode()
            if err.code in ok:
                return {"error": text}
            raise SystemExit(f"{method} {path}: {err.code} {text}")
