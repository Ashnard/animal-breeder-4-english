from pathlib import Path
from hashlib import sha1
import check_rom
import vwf
import species
import general
import graphics_labels
import graphics_scenes
import json
import string
import struct
import bps
from font import label, sign, encode, decode, WIDE_DIGITS

ROOT=check_rom.ROOT
SOURCE=ROOT/'rom/Animal Breeder 4 (Japan).gbc'
OUT=ROOT/'build/Animal Breeder 4 ES.gbc'
SIGN=0x3f8c98

def graphics(put,src):
    for y,row in enumerate(sign(src[SIGN:SIGN+1536],['Nuevo','Continuar','Enlace'])):
        put(SIGN+y*256,row)
    # Menu words are drawn in a small sheet of tiles, five columns wide, and
    # copied to the menu from there. Rearrange it for the longer words. Each
    # box is y, x, a load instruction, height and width.
    for at,old,new in [
        (0x31d0,(0x10,0x0b,3),(0x10,0x0b,5)),  # Verdura
        (0x31e1,(0x11,0x0b,3),(0x11,0x0b,2)),  # Pez
        (0x31f2,(0x10,0x0e,2),(0x11,0x0d,3)),  # Carne
        (0x34c2,(0x11,0x0b,4),(0x11,0x0b,3)),  # Ítems
        (0x34f5,(0x11,0x0f,1),(0x11,0x0e,2)),  # the second half of Grabar
        (0x36b5,(0x10,0x0b,4),(0x10,0x0b,5)),  # Entrenar
        (0x36d7,(0x12,0x0b,3),(0x12,0x0b,5)),  # Descanso
        # Build and size on the two data sheets.
        (0x5c150,(0x11,0x0b,3),(0x11,0x0b,4)),(0x5c161,(0x12,0x0b,4),(0x12,0x0b,5)),
        (0x2980a,(0x11,0x0b,3),(0x11,0x0b,4)),(0x2981b,(0x12,0x0b,4),(0x12,0x0b,5))]:
        put(at,bytes([*new[:2],0x11,1,new[2]]),bytes([*old[:2],0x11,1,old[2]]))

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
        ('¿Eres niña o niño?',12,3,0x50,0x2df97+6),
        ('¿Cómo te llamas?',12,3,0x60,0x2de7d+6),
        ('Niña',5,2,0x40,0x2dfbf+6),('Niño',5,2,0x45,0x2dfbf+13),
        ('Tipo',3,3,0x4a,0x2e0b1+7),('Nombre',3,3,0x4d,0x2e0d9+7)]:
        put(0x2e604+(tile-0x40)*16,label(text,n,bg,0,graphics_labels.letter_columns(text)))
        put(addr,bytes(range(tile,tile+n)))
        if bg==3: put(addr-140,bytes([14])*n)
    for o,s in [(0x2d726,'Hira'),(0x2d756,'Kana'),(0x2d7d6,'ABC'),(0x2d806,'OK')]:
        put(o,label(s,3,2,0))
    # The bouncing selection is six 8x16 sprites. Only columns 1..3 differ.
    for s,dest,n in [('Niña',0x2dbbf,6),('Niño',0x2dc7f,6),
                     ('Hira',0x2d9bf,4),('Kana',0x2da3f,4),
                     ('ABC',0x2dabf,4),('OK',0x2db3f,4)]:
        base=0x2dbbf if s=='Niño' else dest
        pixels=[list(decode(src[o:o+32])) for o in range(base,base+n*32,32)]
        ink=decode(label(s,n,2,3))
        def dot(x,y):
            return 4<=y<12 and ink[(x//8)*64+(y-4)*8+x%8]==3
        for x in range(3,n*8-3):
            for y in range(4,13):
                edge=any(dot(x+i,y+j) for i in (-1,0,1) for j in (-1,0,1))
                p=3 if dot(x,y) else 1 if edge else 2
                pixels[x//8][8*y+x%8]=p
        if s=='Niño': pixels=pixels[1:4]
        put(dest,b''.join(encode(t[:64])+encode(t[64:]) for t in pixels))

def input_letters(put,src):
    # One letter per tile, for the naming screen and for live numbers: the
    # native font, and the Latin keyboard's own copy in reading order.
    letters=string.ascii_uppercase+string.ascii_lowercase
    def cell(c,bg,ink):
        if c not in string.digits: return label(c,1,bg,ink)
        cols=bytes.fromhex(WIDE_DIGITS[int(c)]).ljust(6,b'\0')
        return encode([ink if 1<=x<7 and y and cols[x-1]>>(y-1)&1 else bg for y in range(8) for x in range(8)])
    # The tilde key and its letter code become ñ.
    put(0x3fce4a+0x11*16,cell('ñ',0,3),src[0x3fcf5a:0x3fcf6a])
    put(0x2d6d6,cell('ñ',3,0),src[0x2d6d6:0x2d6e6])
    for i,c in enumerate(string.digits+letters):
        put(0x3fce4a+(0x2a+i)*16,cell(c,0,3))
    tiles=[*range(0xc2,0xe0,2),*range(0xc1,0xe0,2),*range(0xe0,0x100,2),*range(0xe1,0xff,2)]
    for tile,c in zip(tiles,letters+string.digits,strict=True):
        put(0x2d2bf+(tile-0xc0)*16,cell(c,3,0))
    # Names offered when the player leaves the field empty (ニマ and アル).
    text=b''
    for at,name,old in [(0x2c679,'Nima','7d 46'),(0x2c67b,'Al','83 46')]:
        put(at,struct.pack('<H',0x6910+len(text)),bytes.fromhex(old))
        text+=struct.pack(f'<{len(name)+1}H',*(0x34+letters.index(c) for c in name),0xf000)
    put(0x2e910,text)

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
    input_letters(put,src)
    graphics_labels.install(put,src)
    graphics_scenes.install(put,src)
    vwf.install(put,src,json.loads((ROOT/'intro.json').read_text(encoding='utf8')))
    species.install(put,src)
    alloc=general.Allocator(src)
    controls_path=ROOT/'controls.json'
    if controls_path.exists():
        controls=json.loads(controls_path.read_text(encoding='utf8'))
        end=general.install_pairs(put,alloc,controls.pop('pairs'),vwf.program()[1]['pairs'])
        end=general.install_control_tables(put,alloc,src,{int(k,16):v for k,v in controls.items()},base=(end+1)&~1)
        print(f'bank 0 used to {end:04x}')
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
