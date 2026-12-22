from pathlib import Path
from hashlib import sha1
import check_rom
import vwf
import species
import general
import graphics_labels
import graphics_scenes
import json
import bps
from font import label, sign, encode, decode

ROOT=check_rom.ROOT
SOURCE=ROOT/'rom/Animal Breeder 4 (Japan).gbc'
OUT=ROOT/'build/Animal Breeder 4 EN.gbc'
SIGN=0x3f8c98

def graphics(put,src):
    for y,row in enumerate(sign(src[SIGN:SIGN+1536],['New Game','Continue','Link'])):
        put(SIGN+y*256,row)
    # Widen the one-line food menu box 6 from 2 to 3 tiles for "Meat". "Save"
    # needs no patch: the game already draws that label as 2 tiles + 1 tile.
    put(0x31f6,b'\x03',b'\x02')

    # Both bank $0B initializers run with LCD off. Load a 16x3 sheet, select
    # layout 2, redraw keyboard AND buttons, and replay the displaced call.
    put(0x2e570,bytes.fromhex("""
        01 01 01 c5 01 00 66 c5 cd d8 25 e8 04
        3e 02 ea 32 c2 cd eb 47 c3 c4 1e
    """))
    for o in [0x2c070,0x2c112]:
        put(o,bytes.fromhex('cd 70 65'),bytes.fromhex('cd c4 1e'))
    for o in [0x2c074,0x2c11f]:
        put(o,bytes(3),bytes.fromhex('ea 32 c2'))
    # Bank 1 tiles $70..$7e are dynamic name and species fields.
    put(0x2e600,bytes([0,0x14,16,3]))
    for text,n,bg,tile,addr in [
        ('Are you a girl or boy?',12,3,0x50,0x2df97+6),
        ('What is your name?',12,3,0x60,0x2de7d+6),
        ('Girl',5,2,0x40,0x2dfbf+6),('Boy',5,2,0x45,0x2dfbf+13),
        ('Type',3,3,0x4a,0x2e0b1+7),('Name',3,3,0x4d,0x2e0d9+7)]:
        put(0x2e604+(tile-0x40)*16,label(text,n,bg,0))
        put(addr,bytes(range(tile,tile+n)))
        if bg==3: put(addr-140,bytes([14])*n)
    for o,s in [(0x2d726,'Hira'),(0x2d756,'Kana'),(0x2d7d6,'ABC')]:
        put(o,label(s,3,2,0))
    # The bouncing selection is six 8x16 sprites. Only columns 1..3 differ.
    for s,dest,n in [('Girl',0x2dbbf,6),('Boy',0x2dc7f,6),
                     ('Hira',0x2d9bf,4),('Kana',0x2da3f,4)]:
        base=0x2dbbf if s=='Boy' else dest
        pixels=[list(decode(src[o:o+32])) for o in range(base,base+n*32,32)]
        ink=decode(label(s,n,2,3))
        def dot(x,y):
            return 4<=y<12 and ink[(x//8)*64+(y-4)*8+x%8]==3
        for x in range(3,n*8-3):
            for y in range(4,13):
                edge=any(dot(x+i,y+j) for i in (-1,0,1) for j in (-1,0,1))
                p=3 if dot(x,y) else 1 if edge else 2
                pixels[x//8][8*y+x%8]=p
        if s=='Boy': pixels=pixels[1:4]
        put(dest,b''.join(encode(t[:64])+encode(t[64:]) for t in pixels))

def build():
    check_rom.check()
    src=SOURCE.read_bytes()
    for i in range(0,1536,16):
        tile=src[SIGN+i:SIGN+i+16]
        assert encode(decode(tile))==tile
    data=bytearray(src)
    spans=[]
    def put(o,b,old=None):
        end=o+len(b)
        if old is not None: assert src[o:end]==old,hex(o)
        if 0x2e570<=o<0x30000 or 0x3fe160<=o or 0x3cd0<=o<0x4000:
            assert not any(src[o:end]),hex(o)
        assert 0<=o<end<=len(src) and all(end<=a or o>=z for a,z in spans),hex(o)
        spans.append((o,end))
        data[o:end]=b
    graphics(put,src)
    graphics_labels.install(put,src)
    graphics_scenes.install(put,src)
    vwf.install(put,src,json.loads((ROOT/'intro.json').read_text(encoding='utf8')))
    species.install(put,src)
    alloc=general.Allocator(src)
    controls_path=ROOT/'controls.json'
    if controls_path.exists():
        controls={int(k,16):v for k,v in json.loads(controls_path.read_text(encoding='utf8')).items()}
        code_len=len(vwf.program()[0])
        base=(0x3cd0+code_len+0x0f)&~0x0f
        general.install_control_tables(put,alloc,src,controls,base=base)
        alloc.apply(data)
    translations_path=ROOT/'translations.json'
    if translations_path.exists():
        import text as text_mod
        streams={rec['off']:rec for rec in text_mod.extract(src)}
        translations=json.loads(translations_path.read_text(encoding='utf8'))
        general.install_translations(data,streams,translations,alloc)
        alloc.apply(data)
    put(0x14e,((sum(data)-sum(data[0x14e:0x150]))&65535).to_bytes(2,'big'))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(data)
    bps.main(['make',str(SOURCE),str(OUT),str(OUT.with_suffix('.bps'))])
    print(OUT,sha1(data).hexdigest())
if __name__=='__main__': build()
