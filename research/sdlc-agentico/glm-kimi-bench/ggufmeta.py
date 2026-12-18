import struct, sys
f = open(sys.argv[1], 'rb'); pat = sys.argv[2:] or ['']
def u(fmt): return struct.unpack('<'+fmt, f.read(struct.calcsize('<'+fmt)))[0]
def s(): return f.read(u('Q')).decode('utf-8', 'replace')
SZ = {0:'B',1:'b',2:'H',3:'h',4:'I',5:'i',6:'f',7:'?',10:'Q',11:'q',12:'d'}
def val(t):
    if t in SZ: return u(SZ[t])
    if t == 8: return s()
    if t == 9:
        et, n = u('I'), u('Q')
        if et == 8: return [s() for _ in range(n)][:3] + (['...'] if n > 3 else [])
        f.seek(struct.calcsize('<'+SZ[et]) * n, 1); return f'<array {n}>'
assert f.read(4) == b'GGUF'; u('I'); nt, nkv = u('Q'), u('Q')
for _ in range(nkv):
    k = s(); v = val(u('I'))
    if any(p in k for p in pat): print('KV', k, v)
names = []
for _ in range(nt):
    n = s(); nd = u('I'); [u('Q') for _ in range(nd)]; u('I'); u('Q'); names.append(n)
print('tensors', nt); print('match', [n for n in names if any(p and p in n for p in pat)][:12])
print('last blk', max(int(n.split('.')[1]) for n in names if n.startswith('blk.')))
