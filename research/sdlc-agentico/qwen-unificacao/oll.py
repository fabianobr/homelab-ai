"""Helpers mínimos para falar com o Ollama local (só stdlib)."""
import json
import os
import time
import urllib.request

URL = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")


def _post(path, body, timeout=600):
    req = urllib.request.Request(URL + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def ps():
    with urllib.request.urlopen(URL + "/api/ps", timeout=10) as r:
        return [(m["name"], m.get("context_length"), m.get("size_vram"), m.get("size"))
                for m in json.load(r)["models"]]


def unload_all():
    for name, *_ in ps():
        _post("/api/generate", {"model": name, "keep_alive": 0})
    for _ in range(60):
        if not ps():
            return
        time.sleep(1)


def load(model, num_ctx):
    """Carrega o modelo sem gerar nada e devolve o tempo de carga (s)."""
    t = time.time()
    _post("/api/generate", {"model": model, "prompt": "", "keep_alive": "30m",
                            "options": {"num_ctx": num_ctx}})
    return time.time() - t


def chat(model, messages, tools=None, num_ctx=65536, keep_alive="30m", options=None,
         timeout=600):
    """/api/chat sem stream, como o Home Assistant chama. Devolve (mensagem, métricas)."""
    body = {"model": model, "messages": messages, "stream": False, "think": False,
            "keep_alive": keep_alive, "options": {"num_ctx": num_ctx, **(options or {})}}
    if tools:
        body["tools"] = tools
    t = time.time()
    d = _post("/api/chat", body, timeout)
    wall = time.time() - t
    return d["message"], {
        "wall": wall,
        "load": d.get("load_duration", 0) / 1e9,
        "prompt_tokens": d.get("prompt_eval_count", 0),
        "prompt_s": d.get("prompt_eval_duration", 0) / 1e9,
        "out_tokens": d.get("eval_count", 0),
        "out_s": d.get("eval_duration", 0) / 1e9,
    }
