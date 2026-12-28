"""Smoke test: each model must call a tool, then use the result."""
import json
import sys

from bedrock import CFG, client, converse

TOOLS = [{"toolSpec": {"name": "add", "description": "Add two integers.", "inputSchema": {"json": {
    "type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}}}}]

brt = client()
ok = True
for key, m in CFG["models"].items():
    try:
        msgs = [{"role": "user", "content": [{"text": "Use the add tool to compute 1234 + 4321. Then state the result."}]}]
        a1, s1 = converse(brt, m["model_id"], "You are a helpful assistant.", msgs, TOOLS)
        tu = next(b["toolUse"] for b in a1["content"] if "toolUse" in b)
        msgs += [a1, {"role": "user", "content": [{"toolResult": {"toolUseId": tu["toolUseId"], "content": [
            {"text": str(tu["input"]["a"] + tu["input"]["b"])}]}}]}]
        a2, s2 = converse(brt, m["model_id"], "You are a helpful assistant.", msgs, TOOLS)
        text = " ".join(b.get("text", "") for b in a2["content"])
        passed = "5555" in text.replace(",", "")
        print(json.dumps({"model": key, "pass": passed, "call1": s1, "call2": s2}))
        ok &= passed
    except Exception as e:  # noqa: BLE001
        ok = False
        print(json.dumps({"model": key, "pass": False, "error": f"{type(e).__name__}: {e}"[:400]}))
sys.exit(0 if ok else 1)
