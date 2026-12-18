import json,sys,urllib.request,random
model=sys.argv[1]; host=sys.argv[2]; ctx=int(sys.argv[3]); ngpu=int(sys.argv[4]) if len(sys.argv)>4 else 0
base=open('prompt.txt').read()
def run(n, nonce):
    body=json.dumps({"model":model,"prompt":f"[{nonce}] "+base,"stream":False,"think":False,"keep_alive":"60s",
        "options":{"num_predict":n,"temperature":0,"seed":1,"num_ctx":ctx, **({"num_gpu":ngpu} if ngpu else {})}}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(host+'/api/generate',body,{'Content-Type':'application/json'}),timeout=900))
run(8, random.random())
for i in range(3):
    r=run(256, random.random())
    print(f"{host} {model} ctx={ctx}: pp {r['prompt_eval_count']} tok @ {r['prompt_eval_count']/(r['prompt_eval_duration']/1e9):.0f} t/s | tg {r['eval_count']} @ {r['eval_count']/(r['eval_duration']/1e9):.1f} t/s")
