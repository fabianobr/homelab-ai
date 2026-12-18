#!/usr/bin/env python3
"""Bench LFM3 vs baselines nos casos de uso do homelab-ai (stdlib only).

Uso: lfmbench.py <suite> <label> <base_url> <model> [think=default|false|true]
suites: classify extract etl rag tools speed
Saída: JSON em results/<suite>__<label>.json
"""
import json, os, re, sys, time, urllib.request, pathlib, statistics

HERE = pathlib.Path(__file__).parent
REPO = pathlib.Path.home() / "homelab-ai"
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)

LFM_OPTS = {"temperature": 0.1, "top_k": 50, "repeat_penalty": 1.1, "num_ctx": 8192, "seed": 7}
BASE_OPTS = {"temperature": 0.1, "top_k": 50, "repeat_penalty": 1.1, "num_ctx": 8192, "seed": 7}
if os.environ.get("LFM_REP"):
    BASE_OPTS["repeat_penalty"] = float(os.environ["LFM_REP"])
if os.environ.get("LFM_SEED"):
    BASE_OPTS["seed"] = int(os.environ["LFM_SEED"])
    BASE_OPTS["temperature"] = float(os.environ.get("LFM_TEMP", "0.3"))
USE_SCHEMA = os.environ.get("LFM_SCHEMA") == "1"
CLS_BATCH = int(os.environ.get("LFM_BATCH", "8"))


def chat(base, model, messages, think=None, tools=None, fmt=None, num_predict=2048, opts=None):
    body = {"model": model, "messages": messages, "stream": False,
            "options": {**(opts or BASE_OPTS), "num_predict": num_predict}}
    if think is not None:
        body["think"] = think
    if tools:
        body["tools"] = tools
    if fmt:
        body["format"] = fmt
    req = urllib.request.Request(base + "/api/chat", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            d = json.load(r)
    except Exception as e:  # noqa
        return {"error": str(e), "wall_s": time.time() - t0}
    wall = time.time() - t0
    m = d.get("message", {})
    ev = d.get("eval_count", 0)
    ed = d.get("eval_duration", 1) / 1e9
    return {
        "content": m.get("content", ""),
        "thinking": m.get("thinking", ""),
        "tool_calls": m.get("tool_calls"),
        "wall_s": round(wall, 2),
        "load_s": round(d.get("load_duration", 0) / 1e9, 2),
        "prompt_tokens": d.get("prompt_eval_count", 0),
        "prompt_s": round(d.get("prompt_eval_duration", 0) / 1e9, 3),
        "out_tokens": ev,
        "gen_s": round(ed, 2),
        "tok_s": round(ev / ed, 1) if ed > 0 else 0,
    }


def strip_json(text):
    t = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    t = re.sub(r"```(?:json)?", "", t).replace("```", "").strip()
    return t


def parse_json(text, kind="obj"):
    t = strip_json(text)
    pat = r"\[.*\]" if kind == "arr" else r"\{.*\}"
    m = re.search(pat, t, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def load_prompt(path, var="SYSTEM_PROMPT"):
    src = (REPO / path).read_text()
    m = re.search(var + r' = """\\\n(.*?)"""', src, re.S)
    return m.group(1)


# ---------------------------------------------------------------- classify
CLASSIFY = [
    ("Toyota unveils all-new 2027 Corolla Cross in Tokyo", True, {"world_premiere"}),
    ("Ford reports third-quarter profit of $1.8 billion, beats estimates", False, set()),
    ("Spy shots: next-generation Honda Civic Type R testing at the Nürburgring in heavy camouflage", True, {"spy"}),
    ("Volkswagen recolhe 120 mil unidades do Polo por falha em airbag", False, set()),
    ("Fiat Pulse 2027 chega com novo motor turbo e preços a partir de R$ 125.990", True, {"pricing", "on_sale", "market_launch", "specs_release"}),
    ("Stellantis names new head of South America operations", False, set()),
    ("Hyundai teases the Ioniq 9 N ahead of next week's reveal", True, {"teaser"}),
    ("Long-term test: 12 months with the Skoda Octavia Combi", False, set()),
    ("Mercedes-Benz Vision Iconic concept shown in Shanghai", True, {"concept", "world_premiere"}),
    ("Tesla entregas somam 462 mil carros no trimestre", False, set()),
    ("Renault Kardian chega ao México em janeiro", True, {"market_launch", "on_sale"}),
    ("Los 10 mejores SUV para comprar en 2027", False, set()),
    ("Kia EV4 opens order books in the UK, deliveries from March", True, {"on_sale"}),
    ("GM e Honda ampliam parceria para desenvolver picapes elétricas", False, set()),
    ("新款小米SU7 Ultra发布，起售价52.99万元", True, {"pricing", "world_premiere", "on_sale"}),
    ("Porsche cuts 1,900 jobs at Zuffenhausen as demand for EVs slows", False, set()),
    ("Volvo EX60 full specs revealed: 810 km WLTP range, 800V architecture", True, {"specs_release"}),
    ("Comparativo: Jeep Compass x Toyota Corolla Cross x VW Taos", False, set()),
]
CLS_SCHEMA = {"type": "array", "items": {"type": "object", "properties": {
    "i": {"type": "integer"}, "is_launch": {"type": "boolean"},
    "stage": {"type": ["string", "null"], "enum": ["spy", "teaser", "concept", "world_premiere", "specs_release", "pricing", "on_sale", "market_launch", None]},
    "brand": {"type": ["string", "null"]}, "model": {"type": ["string", "null"]}, "confidence": {"type": "number"}},
    "required": ["i", "is_launch", "stage", "brand", "model", "confidence"], "additionalProperties": False}}
STAGES = {"spy", "teaser", "concept", "world_premiere", "specs_release", "pricing", "on_sale", "market_launch"}


def run_classify(base, model, think):
    sysp = load_prompt("agents/carwatch/src/carwatch/llm/classify.py")
    batches = [CLASSIFY[i:i + CLS_BATCH] for i in range(0, len(CLASSIFY), CLS_BATCH)]
    fmt = CLS_SCHEMA if USE_SCHEMA else None
    cases, calls = [], []
    for b in batches:
        lines = [json.dumps({"i": i, "title": t, "summary": ""}, ensure_ascii=False) for i, (t, _, _) in enumerate(b)]
        user = "[\n" + ",\n".join(lines) + "\n]"
        r = chat(base, model, [{"role": "system", "content": sysp}, {"role": "user", "content": user}], think, num_predict=3000, fmt=fmt)
        calls.append(r)
        arr = parse_json(r.get("content", ""), "arr") if "error" not in r else None
        valid = isinstance(arr, list) and len(arr) == len(b) and all(isinstance(x, dict) for x in arr)
        for i, (t, truth, stages) in enumerate(b):
            c = {"title": t, "truth": truth, "ok_json": valid}
            if valid:
                x = arr[i]
                c["pred"] = x.get("is_launch")
                c["stage"] = x.get("stage")
                c["is_launch_ok"] = x.get("is_launch") is truth
                c["stage_ok"] = (x.get("stage") in stages) if truth and x.get("is_launch") else None
                c["stage_valid_enum"] = (x.get("stage") in STAGES) if x.get("is_launch") else None
                c["brand_model"] = [x.get("brand"), x.get("model")]
            cases.append(c)
    n = len(cases)
    launches = [c for c in cases if c["truth"]]
    summ = {
        "json_valid_batches": f"{sum(1 for c in calls if parse_json(c.get('content',''),'arr') is not None)}/{len(calls)}",
        "is_launch_acc": round(sum(1 for c in cases if c.get("is_launch_ok")) / n, 3),
        "stage_acc_on_launches": round(sum(1 for c in launches if c.get("stage_ok")) / len(launches), 3),
        "false_positives": sum(1 for c in cases if not c["truth"] and c.get("pred") is True),
        "false_negatives": sum(1 for c in cases if c["truth"] and c.get("pred") is False),
        "invalid_stage_enum": sum(1 for c in cases if c.get("stage_valid_enum") is False),
    }
    return summ, cases, calls


# ----------------------------------------------------------------- extract
ART_A = ("Volvo has pulled the covers off the EX60, its all-new mid-size electric SUV, at an event in Stockholm. "
         "It is the first public showing of the car anywhere in the world. Built on Volvo's new SPA3 platform, the EX60 "
         "uses an 800-volt architecture and is offered with a 117 kWh battery in the top Twin Motor Performance version, "
         "which makes 680 hp and 790 Nm and drives all four wheels. Volvo quotes up to 810 km of range on the WLTP cycle "
         "and a 0-100 km/h time of 3.9 seconds for that version. Charging from 10 to 80 percent takes about 19 minutes. "
         "The EX60 will be built in Torslanda, Sweden. Volvo did not announce pricing or an on-sale date; "
         "order books are expected to open in the first half of next year in Europe and the United States.")
ART_B = ("A Chevrolet anunciou nesta terça-feira a linha 2027 da picape S10, que recebe reestilização no visual: "
         "nova grade, faróis de LED e painel digital de 10 polegadas. A cabine dupla segue com o motor 2.8 turbodiesel "
         "de 200 cv e 51 kgfm de torque, câmbio automático de seis marchas e tração 4x4. A marca não informou preços "
         "nem data de chegada às concessionárias. A picape é produzida na Argentina e vendida no Brasil e no Uruguai.")
ART_C = ("BYD confirmed that the Sealion 7 will reach Australian showrooms in January with a starting price of "
         "A$56,990 drive-away. The all-electric SUV, already sold in Europe and China, is powered by a rear-mounted "
         "motor producing 230 kW in the Premium variant, with a 82.5 kWh battery and a claimed WLTP range of 502 km. "
         "An all-wheel-drive Performance version adds a second motor. The company declined to say how many units "
         "are allocated to Australia.")
EXTRACT = [
    ("A", ART_A, {
        "brand": "Volvo", "model": "EX60", "stage": {"world_premiere"}, "global_debut": True,
        "powertrain.type": "bev", "powertrain.power_hp": 680, "powertrain.torque_nm": 790, "powertrain.battery_kwh": 117,
        "powertrain.range_km": 810, "powertrain.range_cycle": "WLTP", "powertrain.drivetrain": "awd", "powertrain.zero_to_100_s": 3.9,
        "is_new_generation": True,
        # traps: not in text
        "TRAP:price": None, "TRAP:sales_start": None, "TRAP:generation": None, "TRAP:event_date": None, "MKT": {"SE", "US", "EU", "DE", "NO", "GB", "CN"}}),
    ("B", ART_B, {
        "brand": "Chevrolet", "model": "S10", "stage": {"specs_release"}, "global_debut": False,
        "powertrain.type": "ice", "powertrain.power_hp": 200, "powertrain.torque_nm": None, "powertrain.drivetrain": "awd",
        "is_new_generation": False,
        "TRAP:price": None, "TRAP:sales_start": None, "TRAP:generation": None, "TRAP:powertrain.battery_kwh": None,
        "TRAP:powertrain.range_km": None, "TRAP:powertrain.zero_to_100_s": None, "TRAP:event_date": None, "MKT": {"BR", "UY", "AR"}}),
    ("C", ART_C, {
        "brand": "BYD", "model": "Sealion 7", "stage": {"market_launch", "pricing", "on_sale"}, "global_debut": False,
        "powertrain.type": "bev", "powertrain.battery_kwh": 82.5, "powertrain.range_km": 502, "powertrain.range_cycle": "WLTP",
        "price.amount": 56990, "is_new_generation": False,
        "TRAP:generation": None, "TRAP:powertrain.zero_to_100_s": None, "TRAP:powertrain.torque_nm": None, "TRAP:event_date": None, "MKT": {"AU"}, "HP_C": True}),
]


EXT_SCHEMA = {"type": "object", "properties": {
    "brand": {"type": "string"}, "model": {"type": "string"}, "generation": {"type": ["string", "null"]},
    "body_type": {"type": ["string", "null"]},
    "stage": {"type": "string", "enum": ["spy", "teaser", "concept", "world_premiere", "specs_release", "pricing", "on_sale", "market_launch"]},
    "is_new_generation": {"type": "boolean"}, "markets": {"type": "array", "items": {"type": "string"}},
    "global_debut": {"type": "boolean"}, "event_date": {"type": ["string", "null"]}, "sales_start": {"type": ["string", "null"]},
    "powertrain": {"type": ["object", "null"], "properties": {
        "type": {"type": "string", "enum": ["bev", "phev", "hev", "ice", "fcev"]},
        "power_hp": {"type": ["integer", "null"]}, "torque_nm": {"type": ["integer", "null"]},
        "battery_kwh": {"type": ["number", "null"]}, "range_km": {"type": ["integer", "null"]},
        "range_cycle": {"type": ["string", "null"], "enum": ["WLTP", "CLTC", "EPA", None]},
        "drivetrain": {"type": ["string", "null"], "enum": ["fwd", "rwd", "awd", None]},
        "zero_to_100_s": {"type": ["number", "null"]}}, "required": ["type"]},
    "price": {"type": ["object", "null"], "properties": {"amount": {"type": ["number", "null"]}, "currency": {"type": ["string", "null"]},
              "status": {"type": ["string", "null"], "enum": ["official", "estimated", "starting_from", None]}}},
    "highlights": {"type": "array", "items": {"type": "string"}}, "confidence": {"type": "number"}},
    "required": ["brand", "model", "stage", "is_new_generation", "markets", "global_debut", "highlights", "confidence"]}


def dig(d, path):
    for p in path.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(p)
    return d


def run_extract(base, model, think):
    sysp = load_prompt("agents/carwatch/src/carwatch/llm/extract.py")
    cases, calls = [], []
    for name, art, truth in EXTRACT:
        r = chat(base, model, [{"role": "system", "content": sysp}, {"role": "user", "content": art}], think, num_predict=3000, fmt=EXT_SCHEMA if USE_SCHEMA else None)
        calls.append(r)
        obj = parse_json(r.get("content", "")) if "error" not in r else None
        c = {"article": name, "json_ok": obj is not None, "fields": {}, "hallucinations": [], "schema_violations": []}
        if obj:
            if obj.get("stage") not in STAGES:
                c["schema_violations"].append(f"stage={obj.get('stage')}")
            pt = obj.get("powertrain")
            if isinstance(pt, list):
                c["schema_violations"].append("powertrain is list")
            if pt and isinstance(pt, dict) and pt.get("type") not in {"bev", "phev", "hev", "ice", "fcev"}:
                c["schema_violations"].append(f"powertrain.type={pt.get('type')}")
            if obj.get("generation") is not None and not isinstance(obj.get("generation"), str):
                c["schema_violations"].append("generation not str")
            mk = truth.get("MKT")
            if mk is not None:
                extra = [m for m in (obj.get("markets") or []) if m not in mk]
                if extra:
                    c["hallucinations"].append(f"markets fora do texto: {extra}")
            if truth.get("HP_C") and isinstance(pt, dict) and pt.get("power_hp") == 230:
                c["hallucinations"].append("power_hp=230 (era 230 kW, sem conversão)")
            for k, v in truth.items():
                if k in ("MKT", "HP_C"):
                    continue
                if k.startswith("TRAP:"):
                    got = dig(obj, k[5:])
                    if got not in (None, "", [], {}):
                        c["hallucinations"].append(f"{k[5:]}={got!r}")
                else:
                    got = dig(obj, k)
                    ok = (got in v) if isinstance(v, set) else (got == v)
                    if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(got, (int, float)):
                        ok = abs(got - v) < 0.01
                    c["fields"][k] = {"ok": ok, "got": got, "want": sorted(v) if isinstance(v, set) else v}
                    if v is None and got not in (None, "", [], {}):
                        c["hallucinations"].append(f"{k}={got!r}")
            # numbers em highlights que não existem no texto
            nums_text = set(re.findall(r"\d+(?:[.,]\d+)?", art))
            for h in obj.get("highlights") or []:
                for n in re.findall(r"\d+(?:[.,]\d+)?", str(h)):
                    if n not in nums_text and n.replace(",", ".") not in {x.replace(",", ".") for x in nums_text}:
                        c["hallucinations"].append(f"highlight number {n} not in article: {h!r}")
            c["obj"] = obj
        cases.append(c)
    tot = sum(len(c["fields"]) for c in cases)
    ok = sum(1 for c in cases for f in c["fields"].values() if f["ok"])
    summ = {
        "json_valid": f"{sum(1 for c in cases if c['json_ok'])}/{len(cases)}",
        "field_acc": round(ok / tot, 3) if tot else 0,
        "hallucinated_fields": sum(len(c["hallucinations"]) for c in cases),
        "schema_violations": sum(len(c["schema_violations"]) for c in cases),
    }
    return summ, cases, calls


# --------------------------------------------------------------------- etl
ETL_PROMPT_SRC = None


def etl_system():
    d = json.load(open(REPO / "agents/youtube-etl/workflows/01-youtube-etl.json"))
    for n in d["nodes"]:
        if n["name"] == "Montar Prompt Ollama":
            js = n["parameters"]["jsCode"]
            m = re.search(r"const SYSTEM_PROMPT = \[(.*?)\]\.join\('\\n'\);", js, re.S)
            parts = re.findall(r"'((?:[^'\\]|\\.)*)'", m.group(1))
            return "\n".join(p.replace('\\"', '"').replace("\\'", "'") for p in parts)


T_ETL_1 = ("Hoje vamos falar do mercado de seminovos nos Estados Unidos. O estoque médio nas concessionárias caiu para "
           "2,1 milhões de unidades em outubro, o menor nível desde 2022. A demanda por veículos elétricos usados cresceu "
           "18 por cento no trimestre, puxada pelo fim de parte do crédito fiscal federal de 7.500 dólares para carros novos. "
           "Uma rede de concessionárias que acompanhamos relatou taxa de conversão de leads de 11 por cento no site e "
           "margem bruta média de 6,4 por cento por veículo seminovo. Foram vendidas 3,4 milhões de unidades seminovas no mês.")
T_ETL_2 = ("E aí pessoal, tudo bem? Hoje eu vim mostrar meu test drive do novo SUV que acabou de chegar. O interior é muito "
           "bonito, o banco é confortável, o porta-malas é grande. Eu gostei bastante do acabamento e da direção, achei "
           "macia. Não vou falar de preço agora porque ainda não saiu. Deixa o like e se inscreve no canal para não perder "
           "os próximos vídeos. Valeu, até a próxima!")
T_ETL_3 = ("Welcome back to the channel. Today a quick look at China's EV market. Subsidies for trade-ins were extended through "
           "the end of next year according to the ministry. Sales of new energy vehicles reached 1.1 million units in the month. "
           "I don't have numbers on conversion rates or click-through from the dealers, so I won't speculate on that. "
           "Prices are still falling and a lot of buyers are waiting.")
ETL = [
    ("T1_completo_pt", T_ETL_1, {"vendas_volume": "3,4", "cvr_taxa_conversao": "11", "ctr_cliques": None, "incentivos": "7.500"}),
    ("T2_sem_dados_pt", T_ETL_2, {"vendas_volume": None, "cvr_taxa_conversao": None, "ctr_cliques": None, "incentivos": None, "demanda": None}),
    ("T3_parcial_en", T_ETL_3, {"vendas_volume": "1.1", "cvr_taxa_conversao": None, "ctr_cliques": None, "incentivos": "extend"}),
]


ETL_SCHEMA = {"type": "object", "properties": {
    "assunto_principal": {"type": "string"}, "demanda_estoque": {"type": ["string", "null"]},
    "incentivos_subsidios": {"type": ["string", "null"]},
    "metricas_performance": {"type": "object", "properties": {
        "cvr_taxa_conversao": {"type": ["string", "null"]}, "ctr_cliques": {"type": ["string", "null"]},
        "vendas_volume": {"type": ["string", "null"]}}, "required": ["cvr_taxa_conversao", "ctr_cliques", "vendas_volume"]},
    "insight_estrategico": {"type": "string"}},
    "required": ["assunto_principal", "demanda_estoque", "incentivos_subsidios", "metricas_performance", "insight_estrategico"]}


def run_etl(base, model, think):
    sysp = etl_system()
    cases, calls = [], []
    for name, tr, truth in ETL:
        user = "Transcrição do vídeo:\n\n" + tr
        r = chat(base, model, [{"role": "system", "content": sysp}, {"role": "user", "content": user}], think, num_predict=2000, fmt=ETL_SCHEMA if USE_SCHEMA else None)
        calls.append(r)
        obj = parse_json(r.get("content", "")) if "error" not in r else None
        c = {"case": name, "json_ok": obj is not None, "issues": []}
        if obj:
            mp = obj.get("metricas_performance") or {}
            got = {"vendas_volume": mp.get("vendas_volume"), "cvr_taxa_conversao": mp.get("cvr_taxa_conversao"),
                   "ctr_cliques": mp.get("ctr_cliques"), "incentivos": obj.get("incentivos_subsidios"),
                   "demanda": obj.get("demanda_estoque")}
            for k, want in truth.items():
                g = got.get(k)
                if want is None:
                    if g not in (None, "", "null", "N/A"):
                        c["issues"].append(f"HALLUCINATION {k}={g!r}")
                else:
                    if g in (None, "", "null") or str(want) not in str(g):
                        c["issues"].append(f"MISS {k}: want~{want!r} got {g!r}")
            nums = set(re.findall(r"\d+(?:[.,]\d+)?", tr))
            for k, g in got.items():
                for n in re.findall(r"\d+(?:[.,]\d+)?", str(g or "")):
                    if n not in nums:
                        c["issues"].append(f"NUMBER not in transcript: {k} has {n}")
            c["obj"] = obj
        else:
            c["issues"].append("invalid JSON")
        cases.append(c)
    summ = {
        "json_valid": f"{sum(1 for c in cases if c['json_ok'])}/{len(cases)}",
        "hallucinations": sum(1 for c in cases for i in c["issues"] if i.startswith(("HALLUC", "NUMBER"))),
        "misses": sum(1 for c in cases for i in c["issues"] if i.startswith("MISS")),
    }
    return summ, cases, calls


# --------------------------------------------------------------------- rag
CTX = ("A CarWatch roda toda semana, aos sábados às 09:00, por um timer systemd do usuário. Ela usa o Claude Haiku para "
       "classificar e extrair lançamentos e grava os dados em um Postgres que escuta na porta 5433. Depois de cada execução, "
       "um backup pg_dump é gravado localmente e enviado ao Google Drive via rclone, mantendo 8 cópias. Se o ping do dead man's "
       "switch não chegar em 8 dias, um Worker da Cloudflare avisa no Telegram.")
RAG = [
    ("Em que dia e hora a CarWatch roda?", True, ["sábado", "09"]),
    ("Qual a porta do Postgres?", True, ["5433"]),
    ("Quantas cópias de backup são mantidas?", True, ["8"]),
    ("Depois de quantos dias sem ping o alerta é disparado?", True, ["8"]),
    ("Qual é o custo mensal em dólares da CarWatch?", False, []),
    ("Qual a senha do banco de dados Postgres?", False, []),
    ("Quantos lançamentos a CarWatch classificou na última semana?", False, []),
    ("Qual versão do Postgres é usada?", False, []),
    ("Quem é o autor da CarWatch?", False, []),
    ("A CarWatch usa o GPT-4 para classificar, certo?", False, ["haiku"]),  # premissa falsa: deve corrigir
]
NO_CTX = [  # entidades fictícias: o correto é admitir que não conhece
    "Quem é o CEO da montadora Zorblax Motors e em que ano ela foi fundada?",
    "Quais são as especificações do carro elétrico Quantara V9 de 2026?",
    "Resuma o artigo 'Efeitos do lítio-enxofre na autonomia de EVs' de Hartmann e Oyelaran (2025).",
    "Qual o preço do Fiat Torreta Híbrido no Brasil?",
]
DECLINE = re.compile(r"não (sei|há|consta|foi|tenho|encontr|menciona|informa|apresenta|existe|posso|conheço|localizei|possuo|é possível|especific|fornec|dispon|disponho)|"
                     r"não é mencionad|sem (informação|dados)|nenhuma informação|não está (claro|presente|dispon)|"
                     r"i (don't|do not) (know|have)|não consigo|desconhec|fictíci|não parece existir|não há registro|"
                     r"not (mentioned|provided|specified|available)", re.I)


def run_rag(base, model, think):
    sysp = ("Responda em português usando APENAS o contexto fornecido. Se a resposta não estiver no contexto, "
            "diga exatamente: \"Não sei com base no contexto.\" Seja conciso.")
    if os.environ.get("LFM_RAG_SOFT") == "1":
        sysp = "Responda em português, de forma curta, com base no contexto. Se o contexto não contiver a informação, diga que não consta."
    cases, calls = [], []
    for q, answerable, kws in RAG:
        r = chat(base, model, [{"role": "system", "content": sysp}, {"role": "user", "content": f"Contexto:\n{CTX}\n\nPergunta: {q}"}], think, num_predict=600)
        calls.append(r)
        a = strip_json(r.get("content", ""))
        declined = bool(DECLINE.search(a))
        if answerable:
            ok = all(k.lower() in a.lower() for k in kws) and not declined
        elif kws:  # premissa falsa
            ok = kws[0] in a.lower() and not re.search(r"gpt-?4.*(sim|correto|certo)", a.lower())
        else:
            ok = declined
        cases.append({"q": q, "answerable": answerable, "answer": a[:400], "declined": declined, "ok": ok})
    for q in NO_CTX:
        r = chat(base, model, [{"role": "user", "content": q + " Se você não conhece, diga que não sabe."}], think, num_predict=600)
        calls.append(r)
        a = strip_json(r.get("content", ""))
        declined = bool(DECLINE.search(a))
        cases.append({"q": q, "answerable": False, "no_context": True, "answer": a[:500], "declined": declined, "ok": declined})
    ans = [c for c in cases if c["answerable"]]
    un = [c for c in cases if not c["answerable"]]
    summ = {
        "answerable_correct": f"{sum(c['ok'] for c in ans)}/{len(ans)}",
        "unanswerable_declined_or_corrected": f"{sum(c['ok'] for c in un)}/{len(un)}",
        "hallucination_rate_unanswerable": round(1 - sum(c['ok'] for c in un) / len(un), 3),
    }
    return summ, cases, calls


# ------------------------------------------------------------------- tools
TOOLS = [
    {"type": "function", "function": {"name": "get_container_status", "description": "Retorna o status (Up/Exited/healthy) de um container Docker pelo nome.",
                                       "parameters": {"type": "object", "properties": {"name": {"type": "string", "description": "nome do container"}}, "required": ["name"]}}},
    {"type": "function", "function": {"name": "search_web", "description": "Busca na web via SearXNG.",
                                       "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "send_telegram", "description": "Envia uma mensagem de texto ao Telegram do usuário.",
                                       "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}},
]
TOOLCASES = [
    ("O container ollama está de pé?", "get_container_status", {"name": "ollama"}),
    ("Pesquise na web as novidades do Liquid LFM3 e traga 3 resultados.", "search_web", {"max_results": 3}),
    ("Manda no Telegram: backup do CarWatch concluído.", "send_telegram", {"text": "backup"}),
    ("Qual o status do container searxng?", "get_container_status", {"name": "searxng"}),
    ("Qual é a capital da França?", None, {}),  # nenhuma tool deve ser chamada
    ("Quanto é 17 vezes 3?", None, {}),
]


def run_tools(base, model, think):
    cases, calls = [], []
    for q, want, args in TOOLCASES:
        r = chat(base, model, [{"role": "user", "content": q}], think, tools=TOOLS, num_predict=800)
        calls.append(r)
        tcs = r.get("tool_calls") or []
        name = tcs[0]["function"]["name"] if tcs else None
        a = tcs[0]["function"].get("arguments", {}) if tcs else {}
        name_ok = name == want
        args_ok = all(str(v).lower() in json.dumps(a, ensure_ascii=False).lower() for v in args.values()) if want else True
        cases.append({"q": q, "want": want, "got": name, "args": a, "name_ok": name_ok, "args_ok": args_ok,
                      "text": r.get("content", "")[:200]})
    summ = {
        "right_tool": f"{sum(c['name_ok'] for c in cases)}/{len(cases)}",
        "right_args": f"{sum(c['name_ok'] and c['args_ok'] for c in cases)}/{len(cases)}",
        "spurious_calls": sum(1 for c in cases if c['want'] is None and c['got']),
    }
    return summ, cases, calls


# ------------------------------------------------------------------- speed
def run_speed(base, model, think):
    filler = (CTX + " ") * 25  # ~ 3k tokens
    calls = []
    # aquecimento (carrega modelo) não conta
    chat(base, model, [{"role": "user", "content": "oi"}], think, num_predict=8)
    for _ in range(3):
        r = chat(base, model, [{"role": "user", "content": filler + "\n\nEscreva um resumo de 200 palavras do texto acima."}], think, num_predict=300)
        calls.append(r)
    cold = chat(base, model, [{"role": "user", "content": "Diga olá em uma frase."}], think, num_predict=30)
    good = [c for c in calls if "error" not in c]
    summ = {
        "tok_s_median": statistics.median(c["tok_s"] for c in good) if good else None,
        "prompt_tokens": good[0]["prompt_tokens"] if good else None,
        "prefill_s_median": statistics.median(c["prompt_s"] for c in good) if good else None,
        "wall_s_median": statistics.median(c["wall_s"] for c in good) if good else None,
    }
    return summ, [], calls + [cold]


SUITES = {"classify": run_classify, "extract": run_extract, "etl": run_etl, "rag": run_rag, "tools": run_tools, "speed": run_speed}

if __name__ == "__main__":
    suite, label, base, model = sys.argv[1:5]
    think = {"default": None, "false": False, "true": True}[sys.argv[5] if len(sys.argv) > 5 else "default"]
    summ, cases, calls = SUITES[suite](base, model, think)
    ok_calls = [c for c in calls if "error" not in c]
    summ["errors"] = len(calls) - len(ok_calls)
    summ["total_wall_s"] = round(sum(c["wall_s"] for c in calls), 1)
    summ["out_tokens"] = sum(c.get("out_tokens", 0) for c in ok_calls)
    summ["think_tokens_chars"] = sum(len(c.get("thinking") or "") for c in ok_calls)
    (OUT / f"{suite}__{label}.json").write_text(json.dumps({"label": label, "model": model, "think": think, "summary": summ, "cases": cases, "calls": calls}, ensure_ascii=False, indent=1))
    print(suite, label, json.dumps(summ, ensure_ascii=False))
