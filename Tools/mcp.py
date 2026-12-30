"""Small client for Unreal's local MCP server (127.0.0.1 only).
Usage: mcp.py tools | mcp.py call <tool> <json-args or @file.json>"""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:8000/mcp"
session = None


def post(method, params=None, notify=False):
    global session
    body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
    if not notify:
        body["id"] = 1
    hd = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if session:
        hd["Mcp-Session-Id"] = session
    r = urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), hd), timeout=1500)
    session = r.headers.get("Mcp-Session-Id") or session
    if notify:
        return None
    if "event-stream" in (r.headers.get("Content-Type") or ""):
        for line in r:
            line = line.decode("utf-8").strip()
            if line.startswith("data:"):
                m = json.loads(line[5:])
                if m.get("id") == 1:
                    return m
        return None
    return json.loads(r.read().decode("utf-8"))


sys.stdout.reconfigure(encoding="utf-8")
post("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "local-client", "version": "1"}})
post("notifications/initialized", notify=True)
if sys.argv[1] == "run":        # mcp.py run script.py : execute a script inside the editor
    code = open(sys.argv[2], encoding="utf-8").read()
    res = post("tools/call", {"name": "call_tool", "arguments": {
        "toolset_name": "editor_toolset.toolsets.python_scripting.PythonScriptingTools",
        "tool_name": "execute_python",
        "arguments": {"script": {"content": code, "language": "Python"}}}})
    for c in (res.get("result") or {}).get("content", []):
        t = c.get("text", "")
        try:
            t = json.loads(t)["returnValue"]
        except (ValueError, KeyError, TypeError):
            pass
        print(t)
    if "error" in res:
        print("ERROR", res["error"])
elif sys.argv[1] == "tools":
    print(json.dumps(post("tools/list"), indent=1))
else:
    a = sys.argv[3] if len(sys.argv) > 3 else "{}"
    if a.startswith("@"):
        a = open(a[1:], encoding="utf-8-sig").read()
    res = post("tools/call", {"name": sys.argv[2], "arguments": json.loads(a)})
    for c in (res.get("result") or {}).get("content", []):
        print(c.get("text", "[%s]" % c.get("type")))
    if "error" in res:
        print("ERROR", res["error"])
