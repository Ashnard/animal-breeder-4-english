"""Replay a single cold boot from just before the game enters its naming handler."""
import sys,base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from boot import session
from build import OUT,SOURCE
from species import names,layout
from font import encode
from PIL import Image

def diagnostic():
    data=bytearray(OUT.read_bytes())
    # Fixed-bank bridge to the real bank 17 status menu. Restore bank B for return.
    bridge=bytes.fromhex('01 17 00 c5 cd 13 22 e8 02 cd 00 40 cd 58 40 01 0b 00 c5 cd 13 22 e8 02 c9')
    assert not any(data[0x3f80:0x3f80+len(bridge)])
    data[0x3f80:0x3f80+len(bridge)]=bridge
    # Dispatch animal animation only on the naming path. Menu sets C28D to 1.
    data[0x2c175:0x2c178]=bytes.fromhex('c3 b0 3f')
    assert not any(data[0x3fb0:0x3fb8])
    data[0x3fb0:0x3fb8]=bytes.fromhex('fa 8d c2 b7 c0 c3 a0 41')
    data[0x14e:0x150]=bytes(2)
    data[0x14e:0x150]=(sum(data)&65535).to_bytes(2,'big')
    path=Path('work/species.gbc')
    path.write_bytes(data)
    return path

def expected(s):
    rows=[[0]*64 for _ in range(8)]
    for x,g in layout(s)[1]:
        for y,b in enumerate(g[1:],1):
            for bit in range(8):
                if b&(128>>bit):
                    assert rows[y][x+bit]==0
                    rows[y][x+bit]=3
    return b''.join(encode([v for row in rows for v in row[i:i+8]]) for i in range(0,64,8))

def verify(ids):
    labels=list(names(SOURCE.read_bytes()))
    out=Path('work/species')
    for scene,off,col,first in [('name',0x3770,11,0x77),('menu',0x3400,10,0x40)]:
        for i in ids:
            v=(out/f'{scene}{i:03}.vram').read_bytes()
            assert v[off:off+128]==expected(labels[i]),(scene,i,labels[i])
            assert v[0x1820+col:0x1828+col]==bytes(range(first,first+8))
            assert v[0x3820+col:0x3828+col]==bytes([8])*8
    print(f'PASS: {len(ids)} species in both eight-tile fields')

def tour(ids,jobs=4):
    rom=diagnostic()
    with ThreadPoolExecutor(jobs) as pool:
        list(pool.map(lambda i:capture(rom,ids[i::jobs]),range(jobs)))

def capture(rom,ids):
    out=Path('work/species')
    out.mkdir(parents=True,exist_ok=True)
    with session(rom) as call:
        call('run.frames',n=540)
        call('input.press',keys='start',frames=4)
        call('run.frames',n=60)
        call('input.press',keys='a',frames=4)
        call('run.frames',n=60)
        call('break.add',addr=0x4000,bank=11)
        call('input.press',keys='a',frames=4)
        if call('regs.get')['pc']!='4000': call('run.frames',n=150)
        r=call('regs.get')
        assert r['pc']=='4000' and r['banks']['rom']==11
        call('break.clear')
        call('snapshot.save',name='entry')
        for i in ids:
            for scene,pc in [('name',0x4090),('menu',0x3f80)]:
                call('snapshot.load',name='entry')
                call('mem.write',addr=0xc6a2,data=f'{i:02x}')
                call('mem.write',addr=0xc28d,data='00')
                call('mem.write',addr=0xd0cc,data=f'{i:02x}')
                call('mem.write',addr=0xd0bc,data='3400350000f0')
                call('regs.set',pc=pc)
                call('run.frames',n=55 if scene=='name' else 28)
                f=out/f'{scene}{i:03}'
                f.with_suffix('.png').write_bytes(base64.b64decode(call('screen.capture')['png_b64']))
                f.with_suffix('.vram').write_bytes(bytes.fromhex(call('mem.read',region='vram',offset=0,len=16384)['data']))
if __name__=='__main__':
    ids=[int(a) for a in sys.argv[1:] if a!='--cached'] or range(128)
    if '--cached' not in sys.argv: tour(ids)
    verify(ids)
