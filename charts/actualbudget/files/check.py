"""Read-only Helm checks. Never log API responses or credentials."""
import json
import os

import requests

key = os.environ["KEY"]
headers = {"Authorization": "Bearer " + key, "Accept": "application/json, text/event-stream"}


def get(url):
    auth = {"x-api-key": key} if url.startswith("http://actualbudget-api:5007/v1/") else {}
    response = requests.get(url, headers=auth, timeout=30, allow_redirects=False)
    assert response.status_code == 200, response.status_code
    return response


def rpc(method, params):
    payload = dict(jsonrpc="2.0", id=1, method=method, params=params)
    response = requests.post("http://actualbudget-mcp:4000/mcp", headers=headers,
                             json=payload, timeout=20, allow_redirects=False)
    assert response.status_code == 200, response.status_code
    if "mcp-session-id" in response.headers:
        headers["mcp-session-id"] = response.headers["mcp-session-id"]
    data = next((line[5:] for line in response.text.splitlines()
                 if line.startswith("data:")), response.text)
    return json.loads(data)["result"]


def check_refs(value, root):
    if isinstance(value, list):
        for item in value:
            check_refs(item, root)
    elif isinstance(value, dict):
        if "$ref" in value:
            assert value["$ref"].startswith("#/")
            target = root
            for part in value["$ref"][2:].split("/"):
                target = target[part.replace("~1", "/").replace("~0", "~")]
        for item in value.values():
            check_refs(item, root)


get("http://actualbudget:5006/")
get("http://actualbudget:5006/info")
get("http://actualbudget-mcp:4000/health/readiness")
paths = get("http://actualbudget-api:5007/api-docs/swagger.json").json()["paths"]
budgets = get("http://actualbudget-api:5007/v1/budgets").json()
rows = budgets if isinstance(budgets, list) else budgets["data"]
rpc("initialize", dict(protocolVersion="2025-03-26", capabilities={},
                       clientInfo=dict(name="helm-test", version="1")))
tools = rpc("tools/list", {})["tools"]
for tool in tools:
    check_refs(tool["inputSchema"], tool["inputSchema"])
lookup = "actualbudget_api-get__budgets"
assert lookup in {tool["name"] for tool in tools}
result = rpc("tools/call", dict(name=lookup, arguments={}))
assert not result.get("isError")
for row in rows:
    if row.get("groupId"):
        assert row["groupId"] in str(result)
print("UI, budget list and MCP lookup OK;", len(paths), "paths;", len(tools), "tool schemas checked")
