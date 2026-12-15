"""Species IDs, ROM pointer table and English display data."""
from pathlib import Path
from struct import unpack_from,pack
from font import width, COLUMNS, glyph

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
    rows=(ROOT/'species.tsv').read_text(encoding='utf8').splitlines()
    assert rows[0]=='id\tJapanese\tEnglish'
    for i,(row,original) in enumerate(zip(rows[1:],extract(src),strict=True)):
        idx,jp,en=row.split('\t')
        if int(idx)!=i or jp!=original or not en.strip():
            raise ValueError(f'Species {i}: expected {original}')
        yield en

# Three-column cuts for long labels. Bit zero is the top pixel.
NARROW={
    'A':'7e097e','B':'7f4936','D':'7f413e','E':'7f4941','H':'7f087f',
    'M':'7f020c027f','P':'7f0906','R':'7f1966','S':'264932','T':'017f01',
    'W':'3f4038403f',
    'a':'205478','b':'7f4438','c':'384444','d':'38447f','e':'385458',
    'f':'087e09','g':'48543c','h':'7f0478','i':'7d','k':'7f1028',
    'l':'7f','m':'7c04780478','n':'7c0478','o':'384438','p':'7c1408',
    'q':'08147c','r':'7c04','s':'485424','t':'3f44','u':'3c407c',
    'y':'4c503c',' ':'00'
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
            record=bytes([advance]+[sum(((v>>y)&1)<<(7-j) for j,v in enumerate(cols)) for y in range(7)])
        else:
            record=glyph(c)
        result.append((x,record))
        x+=record[0]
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
            record=bytes([(parts[0][0]-left)&255])
            for x,g in parts:
                record+=pack('<H',glyphs.setdefault(g,0x7000+8*len(glyphs)))
            assert len(record)<=14
            strings+=pack('<H',tiles.setdefault(record,0x400+len(tiles)))
        strings+=pack('<H',0xf000)
    assert len(strings)<=0x1f00 and len(glyphs)<=512 and 0x404a+16*len(tiles)<=0x7000
    put(TABLE,pointers)
    for off,data in [(0x5e100,strings),(0x1c04a,b''.join(r.ljust(16,b'\0') for r in tiles)),
                     (0x1f000,b''.join(glyphs))]:
        put(off,data,bytes(len(data)))
    print(f'{COUNT} species / {len(tiles)} VWF tiles / {len(glyphs)} glyphs')
