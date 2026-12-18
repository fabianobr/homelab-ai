"""Resume results/*.jsonl em tabelas markdown."""
import collections
import glob
import json
import statistics as st


def load(pattern):
    out = []
    for f in sorted(glob.glob(pattern)):
        for line in open(f):
            line = line.strip()
            if line.startswith("{"):
                out.append(json.loads(line))
    return out


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "-"


def suite(name, rows, key):
    if not rows:
        return
    print(f"\n## {name}\n")
    by = collections.defaultdict(list)
    for r in rows:
        by[key(r)].append(r)
    print("| config | acerto | estilo ok | tempo mediano (s) | p90 (s) | chamadas LLM/caso |")
    print("|---|---|---|---|---|---|")
    for k, rs in by.items():
        walls = sorted(r["wall"] for r in rs)
        p90 = walls[int(0.9 * (len(walls) - 1))]
        style = [r.get("style_ok", True) for r in rs]
        print(f"| {k} | {pct(sum(r['ok'] for r in rs), len(rs))} ({sum(r['ok'] for r in rs)}/{len(rs)}) | "
              f"{pct(sum(style), len(style))} | {st.median(walls):.1f} | {p90:.1f} | "
              f"{st.mean(r['llm_calls'] for r in rs):.1f} |")
    print("\nPor caso (acertos/repetições):\n")
    cases = list(dict.fromkeys(r["case"] for r in rows))
    print("| caso | " + " | ".join(by) + " |")
    print("|---|" + "---|" * len(by))
    for c in cases:
        cells = []
        for k, rs in by.items():
            cr = [r for r in rs if r["case"] == c]
            cells.append(f"{sum(r['ok'] for r in cr)}/{len(cr)}" if cr else "-")
        print(f"| {c} | " + " | ".join(cells) + " |")


def main():
    sw = load("results/swap.jsonl")
    if sw:
        print("## Troca de modelos (tempo de carga)\n\n| passo | carga (s) |\n|---|---|")
        step = None
        for r in sw:
            if "step" in r:
                step = r["step"]
            else:
                print(f"| {step} | {r['load_s']} |")
    for f in ("ha_loads", "wa_loads", "hermes_loads"):
        for r in load(f"results/{f}.jsonl"):
            print(f"- {f}: {r['model']}@{r['ctx']} carga fria {r['load_s']} s")
    suite("Voz do Home Assistant", load("results/ha_*_*.jsonl"), lambda r: f"{r['model']}@{r['num_ctx']}")
    suite("Chat do WhatsApp (good-life)", load("results/wa_q*.jsonl"), lambda r: r["model"])
    hs = load("results/hermes_q*.jsonl")
    if hs:
        print("\n## Hermes\n\n| caso | modelo | ok | tempo (s) | tokens entrada |\n|---|---|---|---|---|")
        for r in sorted(hs, key=lambda r: (r["case"], r["model"])):
            tok = (r.get("tokens") or {}).get("input")
            print(f"| {r['case']} | {r['model']} | {'✅' if r['ok'] else '❌'} | {r['wall']} | {tok} |")


if __name__ == "__main__":
    main()
