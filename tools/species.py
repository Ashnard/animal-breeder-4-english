"""Species IDs, ROM pointer table and Spanish display data."""
from pathlib import Path
from struct import unpack_from,pack
from font import width, COLUMNS, glyph, rows, record

ROOT=Path(__file__).resolve().parents[1]
TABLE=0x5c858
COUNT=128
KANA='ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミムメモャヤュユョヨラリルレロワヲン'
CHARS={**dict(enumerate(KANA,0xb8)),15:'ー'}
def extract(src):
    for i in range(COUNT):
        ptr=unpack_from('<H',src,TABLE+2*i)[0]+0x58000
        assert 0x5c9d8<=ptr<0x5cf7a
        name=''
        for j in range(9):
            code=unpack_from('<H',src,ptr+2*j)[0]
            if code==0xf000: break
            name+=CHARS[code]
        else: raise ValueError(f'No terminator for species {i}')
        yield name

def names(src):
    lines=(ROOT/'species.tsv').read_text(encoding='utf8').splitlines()
    assert lines[0]=='id\tJapanese\tSpanish'
    for i,(row,original) in enumerate(zip(lines[1:],extract(src),strict=True)):
        idx,jp,es=row.split('\t')
        if int(idx)!=i or jp!=original or not es.strip():
            raise ValueError(f'Species {i}: expected {original}')
        yield es

# Three-column cuts for long labels. Bit zero is the top pixel.
NARROW={
    'A':'3e053e','B':'3f251a','D':'3f211e','E':'3f2521','H':'3f043f','M':'3f020c023f','O':'1e211e',
    'P':'3f0906','R':'3f0936','S':'222519','T':'013f01','W':'3f4038403f','a':'18243c',
    'b':'3f2418','c':'182424','d':'18243f','e':'183428','f':'043f05','g':'48543c',
    'h':'3f0438','i':'3d','k':'3f1824','l':'3f','m':'3c043c0438','n':'3c0438',
    'o':'182418','p':'7c2418','q':'18247c','r':'3c04','s':'282c14','t':'1f24',
    'u':'1c203c','y':'4c503c',' ':'00','á':'1825bc','é':'1835a8','ó':'182598','ú':'1c21bc','ü':'1d203d','ñ':'3d85b8',
}

def layout(s):
    narrow=width(s)>64
    x=0
    result=[]
    for i,c in enumerate(s):
        if narrow:
            cols=bytes.fromhex(NARROW.get(c,COLUMNS[c]))
            # A trailing r can share its side bearing with the following space.
            advance=len(cols)+1-int(c=='r' and s[i+1:i+2]==' ')
            if c=='c' and s[i+1:i+2]=='k': cols,advance=cols[:2],3
            g=bytes([advance])+rows(cols)[1:]
        else:
            g=glyph(c)
        result.append((x,g))
        x+=g[0]
    if x-1>64: raise ValueError(f'{s} needs {x-1} pixels')
    return x-1,result

def install(put,src):
    # All nine callers keep the source in bank 17, including the dialogue buffer.
    # Relocate only the strings. Native pointers continue to address terminated words.
    strings=bytearray()
    pointers=bytearray()
    glyphs={}
    tiles={}
    for s in names(src):
        w,letters=layout(s)
        pointers+=pack('<H',0x6100+len(strings))
        for left in range(0,w,8):
            parts=[(x,g) for x,g in letters if x<left+8 and x+g[0]>left]
            tile=bytes([(parts[0][0]-left)&255])
            for x,g in parts:
                tile+=pack('<H',glyphs.setdefault(g,0x7000+8*len(glyphs)))
            assert len(tile)<=14
            strings+=pack('<H',tiles.setdefault(tile,0x400+len(tiles)))
        strings+=pack('<H',0xf000)
    assert len(strings)<=0x1f00 and len(glyphs)<=512 and 0x404a+16*len(tiles)<=0x7000
    put(TABLE,pointers)
    for off,data in [(0x5e100,strings),(0x1c04a,b''.join(r.ljust(16,b'\0') for r in tiles)),
                     (0x1f000,b''.join(map(record,glyphs)))]:
        put(off,data,bytes(len(data)))
    print(f'{COUNT} species / {len(tiles)} VWF tiles / {len(glyphs)} glyphs')
