#!/usr/bin/env python3
"""Adaptador mínimo: expõe POST /api/chat (formato Ollama) e traduz para o
/v1/chat/completions de um llama-server. Só o subconjunto que o lfmbench usa.

Uso: shim.py <porta_local> <url_llama_server>
"""
import json, sys, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, UPSTREAM = int(sys.argv[1]), sys.argv[2].rstrip("/")


def translate(body):
    o = body.get("options", {})
    req = {"messages": body["messages"], "stream": False,
           "max_tokens": o.get("num_predict", 2048),
           "temperature": o.get("temperature", 0.1),
           "top_k": o.get("top_k", 50),
           "repeat_penalty": o.get("repeat_penalty", 1.0),
           "seed": o.get("seed", 7)}
    if body.get("tools"):
        req["tools"] = body["tools"]
    fmt = body.get("format")
    if fmt == "json":
        req["response_format"] = {"type": "json_object"}
    elif isinstance(fmt, dict):
        req["response_format"] = {"type": "json_schema", "json_schema": {"name": "out", "schema": fmt}}
    if body.get("think") is not None:
        req["chat_template_kwargs"] = {"enable_thinking": bool(body["think"])}
    return req


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        up = urllib.request.Request(UPSTREAM + "/v1/chat/completions", json.dumps(translate(body)).encode(),
                                    {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(up, timeout=1200) as r:
                d = json.load(r)
        except urllib.error.HTTPError as e:
            msg = e.read().decode(errors="replace")[:500]
            self.send_response(500); self.end_headers(); self.wfile.write(msg.encode()); return
        m = d["choices"][0]["message"]
        tcs = []
        for tc in m.get("tool_calls") or []:
            a = tc["function"].get("arguments") or "{}"
            try:
                a = json.loads(a) if isinstance(a, str) else a
            except json.JSONDecodeError:
                a = {"_raw": a}
            tcs.append({"function": {"name": tc["function"]["name"], "arguments": a}})
        t = d.get("timings", {})
        out = {"message": {"role": "assistant", "content": m.get("content") or "",
                           "thinking": m.get("reasoning_content") or "",
                           "tool_calls": tcs or None},
               "prompt_eval_count": t.get("prompt_n", 0),
               "prompt_eval_duration": int(t.get("prompt_ms", 0) * 1e6),
               "eval_count": t.get("predicted_n", 0),
               "eval_duration": int(t.get("predicted_ms", 1) * 1e6),
               "load_duration": 0}
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
