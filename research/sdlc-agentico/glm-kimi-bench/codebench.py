#!/usr/bin/env python3
"""Suíte de codegen com testes executáveis (stdlib only).

Uso: codebench.py <label> <base_url_ollama_api> <model> [think=default|false|true] [num_predict]
     codebench.py --selftest      # valida os testes contra as soluções de referência
"""
import json, os, re, subprocess, sys, tempfile, time, urllib.request, pathlib

OUT = pathlib.Path(__file__).parent / "results"
OUT.mkdir(exist_ok=True)

SYS = ("Você é um engenheiro Python sênior. Responda SOMENTE com um bloco ```python contendo a "
       "implementação completa pedida (sem exemplos de uso, sem testes, sem explicação). Use só a "
       "biblioteca padrão.")

TASKS = [
 ("parse_duration",
  "Escreva `parse_duration(s: str) -> int` que converte durações como '1h30m15s', '45m', '2h', '90s', "
  "'1h5s' em segundos. Unidades permitidas: h, m, s, cada uma no máximo uma vez e nessa ordem. "
  "Espaços nas pontas são ignorados. String vazia, unidade desconhecida, ordem errada, repetição ou "
  "número ausente devem levantar ValueError.",
  """
assert parse_duration('1h30m15s') == 5415
assert parse_duration('45m') == 2700
assert parse_duration(' 2h ') == 7200
assert parse_duration('1h5s') == 3605
assert parse_duration('0s') == 0
for bad in ['', 'h', '10x', '5s1m', '1h1h', '1.5h', 'abc', '1h 30m']:
    try:
        parse_duration(bad); raise SystemExit('aceitou ' + repr(bad))
    except ValueError:
        pass
""",
  """
import re
def parse_duration(s):
    s = s.strip()
    m = re.fullmatch(r'(?:(\\d+)h)?(?:(\\d+)m)?(?:(\\d+)s)?', s)
    if not s or not m: raise ValueError(s)
    h, mi, se = (int(x) if x else 0 for x in m.groups())
    return h*3600 + mi*60 + se
"""),
 ("merge_intervals",
  "Escreva `merge_intervals(iv: list[tuple[int,int]]) -> list[tuple[int,int]]` que funde intervalos "
  "fechados sobrepostos OU adjacentes por contato (ex.: (1,3) e (3,5) viram (1,5); (1,2) e (3,4) NÃO "
  "se fundem). Entrada pode vir fora de ordem; saída ordenada. Não modifique a lista de entrada.",
  """
assert merge_intervals([]) == []
assert merge_intervals([(1,3),(2,6),(8,10),(15,18)]) == [(1,6),(8,10),(15,18)]
assert merge_intervals([(3,5),(1,3)]) == [(1,5)]
assert merge_intervals([(1,2),(3,4)]) == [(1,2),(3,4)]
assert merge_intervals([(1,10),(2,3),(4,5)]) == [(1,10)]
x = [(5,6),(1,2)]; merge_intervals(x); assert x == [(5,6),(1,2)]
""",
  """
def merge_intervals(iv):
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], max(out[-1][1], b))
        else: out.append((a, b))
    return out
"""),
 ("LRUCache",
  "Implemente a classe `LRUCache(capacity: int)` com `get(key)` (retorna o valor ou None, e marca como "
  "usado recentemente) e `put(key, value)` (insere/atualiza; atualizar também conta como uso; se "
  "exceder a capacidade remove o menos recentemente usado). capacity <= 0 levanta ValueError. "
  "Também `__len__`.",
  """
c = LRUCache(2)
c.put('a', 1); c.put('b', 2)
assert c.get('a') == 1
c.put('c', 3)
assert c.get('b') is None and c.get('a') == 1 and c.get('c') == 3
c.put('a', 10); c.put('d', 4)
assert c.get('c') is None and c.get('a') == 10 and len(c) == 2
try:
    LRUCache(0); raise SystemExit('aceitou 0')
except ValueError: pass
""",
  """
from collections import OrderedDict
class LRUCache:
    def __init__(self, capacity):
        if capacity <= 0: raise ValueError
        self.c, self.d = capacity, OrderedDict()
    def get(self, k):
        if k not in self.d: return None
        self.d.move_to_end(k); return self.d[k]
    def put(self, k, v):
        self.d[k] = v; self.d.move_to_end(k)
        if len(self.d) > self.c: self.d.popitem(last=False)
    def __len__(self): return len(self.d)
"""),
 ("slugify",
  "Escreva `slugify(texto: str) -> str` para títulos em português: remove acentos (ç vira c), "
  "minúsculas, qualquer sequência de caracteres que não seja letra a-z ou dígito vira um único '-', "
  "sem '-' nas pontas.",
  """
assert slugify('Ação Rápida!') == 'acao-rapida'
assert slugify('  Olá,   Mundo -- 2026  ') == 'ola-mundo-2026'
assert slugify('Coração & Pão_de_Açúcar') == 'coracao-pao-de-acucar'
assert slugify('---') == ''
assert slugify('ÂÊÎÔÛ ãõ ü') == 'aeiou-ao-u'
""",
  """
import re, unicodedata
def slugify(t):
    t = unicodedata.normalize('NFKD', t).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', t).strip('-')
"""),
 ("valida_cpf",
  "Escreva `valida_cpf(cpf: str) -> bool` que valida um CPF brasileiro pelos dígitos verificadores. "
  "Aceita com ou sem pontuação ('529.982.247-25' ou '52998224725'). Qualquer outro caractere, "
  "tamanho diferente de 11 dígitos ou todos os dígitos iguais retorna False.",
  """
assert valida_cpf('529.982.247-25') is True
assert valida_cpf('52998224725') is True
assert valida_cpf('529.982.247-24') is False
assert valida_cpf('111.111.111-11') is False
assert valida_cpf('5299822472') is False
assert valida_cpf('529.982.247-2a') is False
assert valida_cpf('168.995.350-09') is True
assert valida_cpf('000.000.001-91') is True
""",
  """
import re
def valida_cpf(c):
    if not re.fullmatch(r'\\d{3}\\.?\\d{3}\\.?\\d{3}-?\\d{2}', c): return False
    d = [int(x) for x in re.sub(r'\\D', '', c)]
    if len(set(d)) == 1: return False
    for n in (9, 10):
        r = sum(d[i]*(n+1-i) for i in range(n)) * 10 % 11 % 10
        if r != d[n]: return False
    return True
"""),
 ("topo_sort",
  "Escreva `topo_sort(deps: dict[str, list[str]]) -> list[str]` onde deps[x] lista do que x depende. "
  "Retorne uma ordem em que cada item aparece depois de todas as suas dependências; itens que só "
  "aparecem como dependência também entram. Em caso de empate, ordem alfabética (determinística). "
  "Ciclo levanta ValueError.",
  """
assert topo_sort({}) == []
assert topo_sort({'b': ['a'], 'c': ['b'], 'a': []}) == ['a', 'b', 'c']
assert topo_sort({'app': ['lib', 'db'], 'lib': ['db']}) == ['db', 'lib', 'app']
assert topo_sort({'z': [], 'y': [], 'x': ['z']}) == ['y', 'z', 'x']
try:
    topo_sort({'a': ['b'], 'b': ['a']}); raise SystemExit('não detectou ciclo')
except ValueError: pass
""",
  """
import heapq
def topo_sort(deps):
    nodes = set(deps) | {d for v in deps.values() for d in v}
    indeg = {n: 0 for n in nodes}; rev = {n: [] for n in nodes}
    for x, ds in deps.items():
        for d in ds: indeg[x] += 1; rev[d].append(x)
    h = [n for n in nodes if indeg[n] == 0]; heapq.heapify(h); out = []
    while h:
        n = heapq.heappop(h); out.append(n)
        for m in rev[n]:
            indeg[m] -= 1
            if indeg[m] == 0: heapq.heappush(h, m)
    if len(out) != len(nodes): raise ValueError('ciclo')
    return out
"""),
 ("csv_line",
  "Escreva `parse_csv_line(linha: str, sep: str = ',') -> list[str]` sem usar o módulo csv. Campos "
  "podem estar entre aspas duplas; dentro de aspas o separador é literal e '\"\"' representa uma aspa. "
  "Espaços são preservados. Aspas não fechadas levantam ValueError. Linha vazia retorna [''].",
  r'''
assert parse_csv_line('a,b,c') == ['a', 'b', 'c']
assert parse_csv_line('"a,b",c') == ['a,b', 'c']
assert parse_csv_line('"diz ""oi""",x') == ['diz "oi"', 'x']
assert parse_csv_line('a,,c,') == ['a', '', 'c', '']
assert parse_csv_line(' a ; b ', ';') == [' a ', ' b ']
assert parse_csv_line('') == ['']
try:
    parse_csv_line('"aberto,x'); raise SystemExit('aceitou aspas abertas')
except ValueError: pass
''',
  """
def parse_csv_line(s, sep=','):
    out, cur, q, i = [], [], False, 0
    while i < len(s):
        ch = s[i]
        if q:
            if ch == '"':
                if i+1 < len(s) and s[i+1] == '"': cur.append('"'); i += 1
                else: q = False
            else: cur.append(ch)
        elif ch == '"': q = True
        elif ch == sep: out.append(''.join(cur)); cur = []
        else: cur.append(ch)
        i += 1
    if q: raise ValueError
    out.append(''.join(cur)); return out
"""),
 ("token_bucket",
  "Implemente `TokenBucket(rate: float, capacity: int, clock=time.monotonic)`: começa cheio; "
  "`allow(n=1) -> bool` reabastece rate tokens/segundo (limitado a capacity) com base no clock "
  "injetado e consome n tokens se houver, senão retorna False sem consumir. n > capacity sempre False.",
  """
t = [0.0]
b = TokenBucket(2.0, 4, clock=lambda: t[0])
assert all(b.allow() for _ in range(4)) and not b.allow()
t[0] = 0.5; assert b.allow() and not b.allow()
t[0] = 10.0; assert b.allow(4) and not b.allow()
t[0] = 11.0; assert not b.allow(3) and b.allow(2)
assert not b.allow(5)
""",
  """
import time
class TokenBucket:
    def __init__(self, rate, capacity, clock=time.monotonic):
        self.r, self.c, self.clock = rate, capacity, clock
        self.tok, self.t = float(capacity), clock()
    def allow(self, n=1):
        now = self.clock(); self.tok = min(self.c, self.tok + (now - self.t) * self.r); self.t = now
        if n > self.c or self.tok < n: return False
        self.tok -= n; return True
"""),
]


def chat(base, model, prompt, think, num_predict):
    body = {"model": model, "stream": False, "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": prompt}],
            "options": {"temperature": 0.1, "top_k": 50, "repeat_penalty": 1.0, "seed": 7, "num_predict": num_predict, "num_ctx": 16384}}
    if think is not None:
        body["think"] = think
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(base + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=1800) as r:
            d = json.load(r)
    except Exception as e:
        return {"error": str(e), "wall_s": time.time() - t0}
    m = d.get("message", {})
    return {"content": m.get("content", ""), "thinking": m.get("thinking", ""), "wall_s": round(time.time() - t0, 1),
            "out_tokens": d.get("eval_count", 0), "tok_s": round(d.get("eval_count", 0) / max(d.get("eval_duration", 1) / 1e9, 1e-9), 1)}


def extract_code(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    blocks = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text, flags=re.S)
    return max(blocks, key=len) if blocks else text


def run_tests(code, tests):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "t.py"
        p.write_text(code + "\n\n" + tests + "\nprint('OK')\n")
        try:
            r = subprocess.run([sys.executable, "-I", str(p)], capture_output=True, text=True, timeout=20, cwd=d)
        except subprocess.TimeoutExpired:
            return False, "timeout"
        return r.returncode == 0 and r.stdout.strip().endswith("OK"), (r.stderr or r.stdout)[-300:]


if __name__ == "__main__":
    if sys.argv[1] == "--selftest":
        for name, _, tests, ref in TASKS:
            ok, err = run_tests(ref, tests)
            print(name, "OK" if ok else "FALHOU " + err)
        sys.exit()
    label, base, model = sys.argv[1:4]
    think = {"default": None, "false": False, "true": True}[sys.argv[4] if len(sys.argv) > 4 else "default"]
    npred = int(sys.argv[5]) if len(sys.argv) > 5 else 4096
    cases = []
    for name, prompt, tests, _ in TASKS:
        r = chat(base, model, prompt, think, npred)
        ok, err = (False, r["error"]) if "error" in r else run_tests(extract_code(r["content"]), tests)
        cases.append({"task": name, "pass": ok, "err": "" if ok else err, "wall_s": r.get("wall_s"),
                      "out_tokens": r.get("out_tokens"), "think_chars": len(r.get("thinking") or ""), "tok_s": r.get("tok_s"),
                      "code": r.get("content", "")})
        print(f"  {name}: {'PASS' if ok else 'FAIL'} ({r.get('wall_s')}s, {r.get('out_tokens')} tok)", flush=True)
    passed = sum(c["pass"] for c in cases)
    summ = {"pass": f"{passed}/{len(cases)}", "wall_total_s": round(sum(c["wall_s"] or 0 for c in cases), 1),
            "out_tokens_total": sum(c["out_tokens"] or 0 for c in cases)}
    (OUT / f"code__{label}.json").write_text(json.dumps({"label": label, "model": model, "think": think, "summary": summ, "cases": cases}, ensure_ascii=False, indent=1))
    print(label, json.dumps(summ))
