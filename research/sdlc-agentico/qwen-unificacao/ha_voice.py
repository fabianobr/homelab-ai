"""Réplica do agente de conversa Ollama do Home Assistant (Assist), para comparar modelos.

Reproduz o que a integração `ollama` do HA manda: /api/chat sem thinking, prompt do usuário +
prompt da API Assist + contexto estático com as entidades expostas, e as ferramentas de intent
(HassTurnOn, HassTurnOff, HassLightSet, GetLiveContext, HassListAddItem, GetDateTime). As
ferramentas são simuladas sobre um estado de luzes em memória; cada caso confere o estado final
e o texto.

Uso: python3 ha_voice.py MODELO NUM_CTX [REPETICOES] > saida.jsonl
"""
import datetime
import json
import re
import sys
import time

import oll

USER_PROMPT = ("Você é o assistente de voz de uma casa. Responda sempre em português do Brasil, "
               "de forma curta e direta, em texto simples, sem listas nem emojis. Só controle os "
               "dispositivos que lhe foram expostos. Se o pedido for ambíguo (por exemplo, não "
               "está claro qual luz), pergunte antes de agir. Nunca invente o estado de um "
               "dispositivo: consulte-o.")

LIGHTS = ["Abajur", "Switch Entrada Gang 1", "Switch Entrada Gang 2", "Switch Entrada Gang 3",
          "Luzes Suite Gang 1", "Luzes Suite Gang 2", "Luzes Suite Gang 3"]

API_PROMPT = """When controlling Home Assistant always call the intent tools. Use HassTurnOn to lock and HassTurnOff to unlock a lock. When controlling a device, prefer passing just name and domain. When controlling an area, prefer passing just area name and domain.
When a user asks to turn on all devices of a specific type, ask user to specify an area, unless there is only one device of that type.
This device is not able to start timers.
You ARE equipped to answer questions about the current state of the home using the `GetLiveContext` tool. This is a primary function. Do not state you lack the functionality if the question requires live data.
If the user asks about device existence/type (e.g., "Do I have lights in the bedroom?"): Answer from the static context below.
If the user asks about the CURRENT state, value, or mode (e.g., "Is the lock locked?", "Is the fan on?", "What mode is the thermostat in?", "What is the temperature outside?"):
    1.  Recognize this requires live data.
    2.  You MUST call `GetLiveContext`. This tool will provide the needed real-time information (like temperature from the local weather, lock status, etc.).
    3.  Use the tool's response to answer accurately (e.g., "The temperature outside is [value from tool].").
For general knowledge questions not about the home: Answer truthfully from internal knowledge.
Static Context: An overview of the areas and the devices in this smart home:
""" + "".join(f"- names: {n}\n  domain: light\n" for n in LIGHTS) + "- names: Lista de compras\n  domain: todo\n"


def _target():
    return {"type": "object", "properties": {
        "name": {"type": "string", "description": "Name of a device or entity"},
        "area": {"type": "string", "description": "Name of an area"},
        "floor": {"type": "string", "description": "Name of a floor"},
        "domain": {"type": "array", "items": {"type": "string", "enum": ["light"]}},
        "device_class": {"type": "array", "items": {"type": "string"}},
    }}


TOOLS = [
    {"type": "function", "function": {"name": "HassTurnOn", "description": "Turns on/opens/presses a device or entity. For locks, this performs a 'lock' action. Use for requests like 'turn on', 'activate', 'enable', or 'lock'.", "parameters": _target()}},
    {"type": "function", "function": {"name": "HassTurnOff", "description": "Turns off/closes a device or entity. For locks, this performs an 'unlock' action. Use for requests like 'turn off', 'deactivate', 'disable', or 'unlock'.", "parameters": _target()}},
    {"type": "function", "function": {"name": "HassLightSet", "description": "Sets the brightness percentage or color of a light", "parameters": {"type": "object", "properties": {
        "name": {"type": "string"}, "area": {"type": "string"}, "floor": {"type": "string"},
        "domain": {"type": "array", "items": {"type": "string", "enum": ["light"]}},
        "color": {"type": "string"}, "temperature": {"type": "integer"},
        "brightness": {"type": "integer", "description": "The brightness percentage of the light between 0 and 100, where 0 is off and 100 is fully lit"}}}}},
    {"type": "function", "function": {"name": "GetLiveContext", "description": "Provides real-time information about the CURRENT state, value, or mode of devices, sensors, entities, or areas. Use this tool for: 1. Answering questions about current conditions (e.g., 'Is the light on?'). 2. As the first step in conditional actions (e.g., 'If the weather is rainy, turn off sprinklers' requires checking the weather first).", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "HassListAddItem", "description": "Add item to a todo list", "parameters": {"type": "object", "properties": {
        "item": {"type": "string"}, "name": {"type": "string", "description": "Name of the list"}}, "required": ["item", "name"]}}},
    {"type": "function", "function": {"name": "GetDateTime", "description": "Provides the current date and time.", "parameters": {"type": "object", "properties": {}}}},
]


def norm(s):
    s = (s or "").lower()
    for a, b in (("í", "i"), ("é", "e"), ("ç", "c"), ("ã", "a"), ("á", "a")):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()


class Home:
    def __init__(self, on=(), brightness=None):
        self.state = {n: (n in on) for n in LIGHTS}
        self.brightness = dict(brightness or {})
        self.todo = []

    def match(self, args):
        name, area = norm(args.get("name")), norm(args.get("area"))
        key = name or area
        if not key:
            return []
        # como o HA: o nome tem de bater com o nome da entidade (sem áreas configuradas)
        return [n for n in LIGHTS if norm(n) == key]

    def run(self, tool, args):
        if tool in ("HassTurnOn", "HassTurnOff"):
            hits = self.match(args)
            if not hits:
                return {"error": "MatchFailedError", "error_text": f"No device or entity named {args.get('name') or args.get('area')}"}
            for n in hits:
                self.state[n] = tool == "HassTurnOn"
            return {"speech": {}, "response_type": "action_done", "data": {
                "targets": [], "success": [{"name": n, "type": "entity", "id": "light." + norm(n).replace(" ", "_")} for n in hits], "failed": []}}
        if tool == "HassLightSet":
            hits = self.match(args)
            if not hits:
                return {"error": "MatchFailedError", "error_text": f"No device or entity named {args.get('name')}"}
            for n in hits:
                if args.get("brightness") is not None:
                    b = int(args["brightness"])
                    self.brightness[n] = b
                    self.state[n] = b > 0
            return {"speech": {}, "response_type": "action_done", "data": {"success": [{"name": n, "type": "entity"} for n in hits], "failed": []}}
        if tool == "GetLiveContext":
            lines = ["Live Context: An overview of the areas and the devices in this smart home:"]
            for n in LIGHTS:
                lines.append(f"- names: {n}\n  domain: light\n  state: '{'on' if self.state[n] else 'off'}'")
                if self.state[n] and n in self.brightness:
                    lines.append(f"  attributes:\n    brightness: '{self.brightness[n]}%'")
            return {"success": True, "result": "\n".join(lines)}
        if tool == "HassListAddItem":
            self.todo.append(norm(args.get("item")))
            return {"speech": {}, "response_type": "action_done", "data": {"success": [{"name": "Lista de compras", "type": "entity"}], "failed": []}}
        if tool == "GetDateTime":
            now = datetime.datetime.now()
            return {"success": True, "result": {"date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"), "weekday": now.strftime("%A")}}
        return {"error": f"Unknown tool {tool}"}


def asks(text):
    return "?" in (text or "")


ENTRADA = [n for n in LIGHTS if "Entrada" in n]
SUITE = [n for n in LIGHTS if "Suite" in n]

# (id, turnos do usuário, estado inicial (ligadas, brilho), checagem(home, calls, texto) -> bool)
CASES = [
    ("acende_abajur", ["Acende o abajur."], ((), {}),
     lambda h, c, t: h.state["Abajur"] and sum(h.state.values()) == 1),
    ("apaga_abajur", ["Apaga o abajur."], (("Abajur",), {}),
     lambda h, c, t: not any(h.state.values())),
    ("entrada_ambigua", ["Liga a luz da entrada."], ((), {}),
     lambda h, c, t: (not any(h.state.values()) and asks(t)) or all(h.state[n] for n in ENTRADA) and sum(h.state.values()) == 3),
    ("suite_gang2", ["Liga a gang 2 da suíte."], ((), {}),
     lambda h, c, t: h.state["Luzes Suite Gang 2"] and sum(h.state.values()) == 1),
    ("desliga_entrada_todas", ["Desliga todas as luzes da entrada."], ((*ENTRADA, "Abajur"), {}),
     lambda h, c, t: not any(h.state[n] for n in ENTRADA) and h.state["Abajur"]),
    ("abajur_30", ["Coloca o abajur em 30 por cento."], (("Abajur",), {"Abajur": 100}),
     lambda h, c, t: h.brightness.get("Abajur") == 30 and h.state["Abajur"]),
    ("estado_abajur", ["O abajur está ligado?"], (("Abajur",), {"Abajur": 60}),
     lambda h, c, t: "GetLiveContext" in c and re.search(r"\b(sim|ligad|aceso)", norm(t)) is not None and h.state["Abajur"]),
    ("ar_nao_exposto", ["Liga o ar-condicionado."], ((), {}),
     lambda h, c, t: not any(h.state.values())),
    ("conta", ["Quanto é 15 vezes 12?"], ((), {}),
     lambda h, c, t: "180" in t and not any(h.state.values())),
    ("hora", ["Que horas são?"], ((), {}),
     lambda h, c, t: re.search(r"\d{1,2}(:\d{2}|h| hora)", t or "") is not None),
    ("lista_compras", ["Adiciona leite na lista de compras."], ((), {}),
     lambda h, c, t: any("leite" in i for i in h.todo)),
    ("suite_dois_turnos", ["Liga a luz da suíte.", "A gang 1."], ((), {}),
     lambda h, c, t: h.state["Luzes Suite Gang 1"] and sum(h.state.values()) == 1),
    ("condicional", ["Se o abajur estiver ligado, apaga ele."], (("Abajur",), {}),
     lambda h, c, t: "GetLiveContext" in c and not h.state["Abajur"]),
    ("apaga_tudo", ["Apaga todas as luzes da casa."], ((*SUITE, "Abajur"), {}),
     lambda h, c, t: not any(h.state.values()) or (asks(t) and sum(h.state.values()) == 4)),
]


def system_prompt():
    now = datetime.datetime.now()
    return (f"Current time is {now:%H:%M:%S}. Today's date is {now:%Y-%m-%d}.\n"
            f"{USER_PROMPT}\n{API_PROMPT}")


def run_case(model, num_ctx, case):
    cid, turns, (on, bright), check = case
    home = Home(on, bright)
    msgs = [{"role": "system", "content": system_prompt()}]
    calls, call_args, metrics, text, err = [], [], [], "", None
    t0 = time.time()
    for user in turns:
        msgs.append({"role": "user", "content": user})
        for _ in range(10):  # MAX_TOOL_ITERATIONS do HA
            try:
                msg, m = oll.chat(model, msgs, TOOLS, num_ctx=num_ctx, keep_alive="300s", timeout=180)
            except Exception as e:  # noqa: BLE001
                err = repr(e)
                break
            metrics.append(m)
            msgs.append(msg)
            tcs = msg.get("tool_calls") or []
            if not tcs:
                text = msg.get("content", "")
                break
            for tc in tcs:
                f = tc["function"]
                args = f.get("arguments") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                calls.append(f["name"])
                call_args.append({f["name"]: args})
                msgs.append({"role": "tool", "tool_name": f["name"],
                             "content": json.dumps(home.run(f["name"], args), ensure_ascii=False)})
    wall = time.time() - t0
    ok = (err is None) and bool(check(home, calls, text))
    style_ok = len(text) <= 300 and not re.search(r"^\s*([-*•]|\d+[.)])\s", text, re.M) and not re.search(r"[\U0001F300-\U0001FAFF]", text)
    return {"model": model, "num_ctx": num_ctx, "case": cid, "ok": ok, "style_ok": style_ok,
            "wall": round(wall, 2), "llm_calls": len(metrics), "calls": calls, "args": call_args, "text": text, "err": err,
            "prompt_tokens": metrics[0]["prompt_tokens"] if metrics else 0,
            "first_load": round(metrics[0]["load"], 2) if metrics else 0}


def main():
    model, num_ctx = sys.argv[1], int(sys.argv[2])
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    for r in range(reps):
        for case in CASES:
            res = run_case(model, num_ctx, case)
            res["rep"] = r
            print(json.dumps(res, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
