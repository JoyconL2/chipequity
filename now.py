import os
os.chdir('load');s=open('chip_build.py').read();G={};exec(compile(s[:s.index('MINP = {2')],'c','exec'),G);D=G['D'];S='2026-27';si=G['SI'][S];nm=dict(zip(G['ids'],D['names']));d=G['disp'][1];d=d[d.window_end==S];R=[]
c3=G['C3']
for p,r,o,dd in zip(d.player,d.rapm,d.o_rapm,d.d_rapm):
    v={b:G['value'](int(p),si,1,r,o,dd,b) for b in(0.0,.2,.4,1.0)}
    if v[.4]: R.append((v[0.0][0],nm.get(int(p)),[tuple(round(z,2) for z in v[b]) for b in(0.0,.2,.4,1.0)]))
R.sort(key=lambda z:-z[0])
for i,z in enumerate(R[:25],1): print('ROW',i,z[1],z[2])
for i,z in enumerate(R,1):
    if z[1] and z[1].startswith('Nikola Jok'): print('JOK',i,len(R),z)
