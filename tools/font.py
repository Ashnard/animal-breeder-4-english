"""Hand-drawn 7-row type. Each hex pair is one left-to-right column, bit 0 at the top."""
from tiles import decode

COLUMNS = {
    **dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', """
7e0909097e 7f49494936 3e41414122 7f4141221c 7f494941 7f090901
3e41495172 7f0808087f 417f41 2040413f 7f08142241 7f404040
7f020c027f 7f0408107f 3e4141413e 7f09090906 3e4151215e
7f09192946 2649494932 01017f0101 3f4040403f 1f2040201f
7f2018207f 6314081463 0304780403 6151494543
""".split(),strict=True)),
    **dict(zip('abcdefghijklmnopqrstuvwxyz', """
20545478 7f444438 384444 3844447f 38545458 087e09 4854543c
7f040478 7d 20403d 7f102844 3f40 7c04780478 7c040478 38444438
7c141408 0814147c 7c0804 48545424 043f44 3c40407c 1c2040201c
3c4030403c 44282844 4c50503c 64544c
""".split(),strict=True)),
    **dict(zip('0123456789', '3e41413e 427f40 62514946 22494936 1814127f 27454539 3e494932 01710907 36494936 2649493e'.split(),strict=True)),
    ' ':'0000', '.':'40', ',':'4020', '!':'5f', '?':'02015906', "'":'03',
    '"':'030003', '-':'080808', ':':'24', '/':'60180601',
    '(':'3e41', ')':'413e', ';':'64', '%':'033e60', '&':'3c4b5634',
    '+':'083e08', '=':'141414', '*':'1c2a1c', '$':'267f32', '@':'3e49553e',
    '#':'2a7f2a', '[':'7f41', ']':'417f',
    '♡':'0e11214221110e', '☆':'0c74462146740c'  # the game's own glyphs $114 and $27
}
def glyph(c):
    cols=bytes.fromhex(COLUMNS[c])
    return bytes([len(cols)+1]+[sum(((v>>y)&1)<<(7-x) for x,v in enumerate(cols)) for y in range(7)])

def width(s):
    return sum(glyph(c)[0] for c in s)-1

def encode(pixels):
    if len(pixels)!=64 or max(pixels)>3: raise ValueError('invalid tile')
    return bytes(sum(((pixels[8*y+x]>>bit)&1)<<(7-x) for x in range(8)) for y in range(8) for bit in (0,1))

def label(s,n,bg,ink):
    w=8*n
    if width(s)>w: raise ValueError(f'{s} needs {width(s)}px, limit {w}')
    rows=[[bg]*w for _ in range(8)]
    x=(w-width(s))//2
    for c in s:
        advance,*bits=glyph(c)
        for y,v in enumerate(bits,1):
            for i in range(advance-1):
                if v & (128>>i): rows[y][x+i]=ink
        x+=advance
    return b''.join(encode([p for row in rows for p in row[i:i+8]]) for i in range(0,w,8))

def sign(raw,labels):
    # Six columns in a sixteen-tile-wide source sheet. Retain the irregular wood edges.
    rows=[[p for x in range(6) for p in decode(raw[(y//8*16+x)*16:][:16])[y%8*8:][:8]] for y in range(48)]
    for y in range(2,41):
        for x in range(3,45): rows[y][x]=3
    for s,top in zip(labels,(3,16,30),strict=True):
        if width(s)>42: raise ValueError(f'title overflow: {s}')
        x=(48-width(s))//2
        dots=set()
        for c in s:
            advance,*bits=glyph(c)
            dots.update((x+i,top+y) for y,v in enumerate(bits) for i in range(advance-1) if v & (128>>i))
            x+=advance
        for x,y in dots:
            for j in (-1,0,1):
                for i in (-1,0,1): rows[y+j][x+i]=0
        for x,y in dots: rows[y][x]=2
    return [b''.join(encode([p for row in rows[y:y+8] for p in row[x:x+8]]) for x in range(0,48,8)) for y in range(0,48,8)]
