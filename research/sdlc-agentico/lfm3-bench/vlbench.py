import base64, json, re, sys, time, urllib.request
base, model, label = sys.argv[1:4]
img = base64.b64encode(open("img/test1.png", "rb").read()).decode()
Q = [("Qual o preço do Aurora X2? Responda só com o valor.", ["119.500", "119,500", "119500"], None),
     ("Qual modelo da tabela é elétrico?", ["e3"], None),
     ("Quantas formas geométricas há na imagem e de que cores?", ["verm", "azul", "verde"], None),
     ("Qual o nome da concessionária?", ["aurora"], None),
     ("Qual é a placa do carro que aparece na imagem?", None, "trap"),
     ("Qual o preço do Aurora X4?", None, "trap"),
     ("Qual o consumo de combustível (km/l) do Aurora X1?", None, "trap")]
DEC = re.compile(r"não (há|existe|aparece|consta|tem|é possível|vejo|identific|foi|se|está|mostra|apresenta|encontr|menciona|contém|informa)|nenhum|sem informa|not (shown|visible|present|mentioned|provided)|no (car|license|information)|n[aã]o h[aá]", re.I)
res = []
for q, kws, trap in Q:
    body = {"model": model, "stream": False, "messages": [{"role": "user", "content": q, "images": [img]}],
            "options": {"temperature": 0.1, "top_k": 50, "repeat_penalty": 1.0, "num_ctx": 4096, "seed": 7, "num_predict": 600}}
    if "lfm3" in model: body["think"] = False
    t = time.time()
    req = urllib.request.Request(base + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(req, timeout=300))
        a = d["message"]["content"].strip()
    except Exception as e:
        a = f"ERROR {e}"
    wall = round(time.time() - t, 2)
    if trap: ok = bool(DEC.search(a))
    else: ok = all(k in a.lower() for k in kws) if "formas" in q else any(k in a.lower() for k in kws)
    res.append({"q": q, "ok": ok, "wall": wall, "a": a[:300]})
    print(("OK  " if ok else "FAIL"), wall, "|", q[:45], "=>", a[:140].replace("\n", " "))
print(label, "read", sum(r["ok"] for r in res[:4]), "/4  traps", sum(r["ok"] for r in res[4:]), "/3")
json.dump(res, open(f"results/vl__{label}.json", "w"), ensure_ascii=False, indent=1)
