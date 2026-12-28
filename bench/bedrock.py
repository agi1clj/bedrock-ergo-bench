"""One ConverseStream call. Same request shape for every model."""
import json
import pathlib
import time

import boto3
from botocore.config import Config

CFG = json.loads((pathlib.Path(__file__).parent.parent / "models.json").read_text())


def client():
    return boto3.client(
        "bedrock-runtime",
        region_name=CFG["region"],
        config=Config(retries={"max_attempts": 1, "mode": "standard"}, read_timeout=600),
    )


CACHE_POINT = {"cachePoint": {"type": "default"}}


def converse(brt, model_id, system, messages, tools, cache_points=False, extra_fields=None):
    """Returns (assistant_message, stats). No retries here; the caller counts them.

    cache_points adds explicit cache points after the system prompt and the newest message.
    """
    start = time.monotonic()
    system_blocks = [{"text": system}]
    if cache_points:
        system_blocks.append(CACHE_POINT)
        messages = messages[:-1] + [{**messages[-1], "content": messages[-1]["content"] + [CACHE_POINT]}]
    extra = {"additionalModelRequestFields": extra_fields} if extra_fields else {}
    resp = brt.converse_stream(
        **extra,
        modelId=model_id,
        system=system_blocks,
        messages=messages,
        toolConfig={"tools": tools},
        inferenceConfig={"maxTokens": CFG["max_tokens"]},
    )
    blocks, ttft, usage, stop, trace = {}, None, {}, None, []
    for ev in resp["stream"]:
        if "contentBlockStart" in ev:
            s = ev["contentBlockStart"]
            tu = s["start"].get("toolUse")
            if tu:
                blocks[s["contentBlockIndex"]] = {"toolUse": {"toolUseId": tu["toolUseId"], "name": tu["name"], "input": ""}}
        elif "contentBlockDelta" in ev:
            d = ev["contentBlockDelta"]
            i, delta = d["contentBlockIndex"], d["delta"]
            if ttft is None:
                ttft = time.monotonic() - start
            if "text" in delta:
                blocks.setdefault(i, {"text": ""})["text"] += delta["text"]
            elif "toolUse" in delta:
                blocks[i]["toolUse"]["input"] += delta["toolUse"].get("input", "")
            elif "reasoningContent" in delta:
                # Reasoning must go back to the model unchanged: readable text with its signature, or the encrypted bytes.
                rc = delta["reasoningContent"]
                trace.append(f"{i}:" + ",".join(f"{k}={len(v)}" for k, v in rc.items()))
                if "redactedContent" in rc:
                    r = blocks.setdefault(i, {"reasoningContent": {"redactedContent": b""}})
                    r["reasoningContent"]["redactedContent"] += rc["redactedContent"]
                else:
                    r = blocks.setdefault(i, {"reasoningContent": {"reasoningText": {"text": ""}}})
                    rt = r["reasoningContent"]["reasoningText"]
                    rt["text"] += rc.get("text", "")
                    if "signature" in rc:  # a signature can arrive in more than one delta
                        rt["signature"] = rt.get("signature", "") + rc["signature"]
        elif "messageStop" in ev:
            stop = ev["messageStop"]["stopReason"]
        elif "metadata" in ev:
            usage = ev["metadata"].get("usage", {})
    content = []
    for i in sorted(blocks):
        b = blocks[i]
        if "toolUse" in b:
            raw = b["toolUse"]["input"]
            try:
                b["toolUse"]["input"] = json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                b["toolUse"]["input"] = {"_invalid_json": raw}
        if b.get("text") == "":
            continue
        content.append(b)
    stats = {
        "ttft_s": ttft,
        "latency_s": time.monotonic() - start,
        "stop_reason": stop,
        "reasoning_deltas": trace,
        "input_tokens": usage.get("inputTokens", 0),
        "output_tokens": usage.get("outputTokens", 0),
        "cache_read_tokens": usage.get("cacheReadInputTokens", 0),
        "cache_write_tokens": usage.get("cacheWriteInputTokens", 0),
    }
    return {"role": "assistant", "content": content}, stats
