"""Hand-drawn 7-row type. Each hex pair is one left-to-right column, bit 0 at the top.

Capitals fill rows 0-5 and descenders reach row 6. Saves store species names as
tile numbers that depend on glyph widths, so keep every width as it is.
"""
from tiles import decode

COLUMNS = {
    **dict(zip('ABCDEFGHIJKLMNOPQRSTUVWXYZ', """
3e0909093e 3f2525251a 1e21212121 3f2121211e 3f252521 3f050501 1e21212939
3f0404043f 213f21 1020201f 3f040c1221 3f202020 3f020c023f 3f0204083f
1e2121211e 3f09090906 1e2129112e 3f09091926 2225252519 01013f0101
1f2020201f 0f1020100f 3f100c103f 21120c1221 0304380403 3129252321
""".split(),strict=True)),
    **dict(zip('abcdefghijklmnopqrstuvwxyz', """
1824243c 3f242418 182424 1824243f 18342c28 043f05 4854543c 3f040438 3d
40403d 3f081824 1f20 3c043c0438 3c040438 18242418 7c242418 1824247c
3c0804 282c3414 041f24 1c20203c 0c1020100c 1c201c201c 24181824 4c50503c
342c2c
""".split(),strict=True)),
    **dict(zip('0123456789', '1e21211e 223f20 39252522 2125251a 0f08083f 27252519 1e252518 01310d03 1a25251a 0629291e'.split(),strict=True)),
    ' ':'0000', '.':'20', ',':'4030', '!':'2f', '?':'012d0502', "'":'03', '"':'030003',
    '-':'080808', ':':'24', '/':'20180601', '(':'1e21', ')':'211e', ';':'34', '%':'310c23',
    '&':'1a251a28', '+':'081c08', '=':'141414', '*':'0a040a', '$':'267f32', '@':'3e49553e', '#':'2a7f2a',
    '[':'3f21', ']':'213f',
    '♡':'0e11214221110e', '☆':'0c74462146740c',  # the game's own glyphs $114 and $27
    '~':'100808101008',  # native-style, for typed names
}
# Six-pixel digits for fields that print one digit per tile.
WIDE_DIGITS='1e212121211e 0000223f20 223129292522 12212525251a 080c0a093f08 172525252519 1c2625252518 030131090503 1a252525251a 06292929190e'.split()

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
