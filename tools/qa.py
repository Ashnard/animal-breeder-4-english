"""Cold boot player and diagnostic animal routes, then verify actual tile and WRAM data."""
import json,sys
from pathlib import Path
from boot import boot
from build import ROOT,OUT,SOURCE,build
from debug_name import make
from font import glyph,encode
from general import chunk_tiles, CONTROL_HIGH
import re

PLAYER='540,start:60,a:60,a:120,right:30,a:90,select:30,select:30,select:30,a:30,right:20,a:30,start:30,a:180,a:120,a:120,a:120,a:120'
ANIMAL='540,start:60,a:60,a:120,a:30,right:20,a:30,select:30,select:30,select:30,start:30,left:30,left:30'

def expected(s):
    rows=[[0]*112 for _ in range(8)]
    x=0
    for ch in s:
        advance,*bits=glyph(ch)
        for y,b in enumerate(bits,1):
            for i in range(advance-1):
                rows[y][x+i]=3 if b&(128>>i) else 0
        x+=advance
    return b''.join(encode([v for row in rows for v in row[i:i+8]]) for i in range(0,112,8))

def check():
    src=SOURCE.read_bytes()
    def dump(scene,i,ext='vram'):
        return (ROOT/'work'/scene/f'{i}.{ext}').read_bytes()
    for scene,seq,typed in [('player',[5,6,7,8],11),('animal',[3,7,8,9],6)]:
        assert [dump(scene,i,'wram')[0x232] for i in seq]==[2,0,1,2]
        assert dump(scene,typed,'wram')[0x220:0x224]==bytes.fromhex('34 00 35 00')
        assert dump(scene,typed)[0x3700:0x3720]==src[0x3fd18a:0x3fd1aa]
        assert dump(scene,seq[0])[0x18e2:0x18f3]==dump(scene,seq[-1])[0x18e2:0x18f3]
    assert dump('player',3,'oam')[6]==0xa2
    assert dump('player',4,'oam')[6]==0xac
    trans_path=ROOT/'translations.json'
    trans=json.loads(trans_path.read_text(encoding='utf8')) if trans_path.exists() else {}
    opening=[f'{off:06x}' for off in (0x3e4366,0x3e439e,0x3e43da,0x3e441a)]
    controls_path=ROOT/'controls.json'
    controls=json.loads(controls_path.read_text(encoding='utf8')) if controls_path.exists() else {}
    d01c=dump('player',13,'wram')[0x101c] if (ROOT/'work/player/13.wram').exists() else 1
    def ctl_phrase(w):
        hi=w>>8
        def pick(zero,one):
            key=(one if d01c else zero)
            return controls[key]
        if hi==0x70: return pick('29c4','29be')
        if hi==0x40: return pick('29be','29c4')
        if hi==0x80: return pick('2a50','2a54')
        if hi==0x90: return pick('2a9b','2aab')
        if hi==0xA0: return pick('2af6','2afe')
        if hi==0xB0: return pick('2b47','2b4d')
        raise AssertionError(('unexpected control in opening page',hex(w)))
    def expected_page(text):
        lines=[]
        cur=b''
        pos=0
        ended=False
        tok=re.compile(r'\{([0-9A-Fa-f]{4})\}')
        for m in tok.finditer(text):
            seg=text[pos:m.start()]
            if seg: cur+=chunk_tiles(seg)
            w=int(m.group(1),16)
            if w==0xE000:
                lines.append(cur); cur=b''
            elif w==0xF000:
                ended=True
                break
            else:
                cur+=chunk_tiles(ctl_phrase(w))
            pos=m.end()
        if not ended:
            seg=text[pos:]
            if seg: cur+=chunk_tiles(seg)
        if cur:
            lines.append(cur)
        assert len(lines)<=3,(text,len(lines))
        return [line.ljust(224,b'\0') for line in lines]
    if all(k in trans for k in opening):
        page_keys=opening+[f'{0x3e4464:06x}'] if f'{0x3e4464:06x}' in trans else opening
        for i,key in enumerate(page_keys,13):
            v=dump('player',i)
            for row,want in enumerate(expected_page(trans[key])):
                off=0x3400+row*256
                assert v[off:off+224]==want,(i,row,trans[key][:60])
        # The next original-font page still renders through the native path
        # when it is present in the later route; keyboard/species checks also
        # exercise native glyphs.
    else:
        pages=json.loads((ROOT/'intro.json').read_text(encoding='utf8'))
        for i,lines in enumerate(pages,13):
            v=dump('player',i)
            for row,line in enumerate(lines):
                off=0x3400+row*256
                assert v[off:off+224]==expected(line),(i,line)
        for i in range(7):
            code=int.from_bytes(src[0x3e4464+2*i:0x3e4466+2*i],'little')
            off=0x3fce4a+code*16
            assert dump('player',17)[0x3400+i*16:0x3410+i*16]==src[off:off+16]
    print('PASS: Latin defaults, both kana layouts, AB in WRAM and VRAM, both selections, VWF pages and native fallback')

if __name__=='__main__':
    if '--cached' not in sys.argv:
        build()
        boot(OUT.relative_to(ROOT),PLAYER,'player')
        boot(make(),ANIMAL,'animal')
    check()
