import json,subprocess,sys
from contextlib import contextmanager
from pathlib import Path
from PIL import Image

@contextmanager
def session(rom):
    p=subprocess.Popen(['docker','run','--rm','-i','--network','none','-v',f'{Path.cwd()}:/src:ro','-w','/src','gcc:14-bookworm','gbemu-cli/build/gbemu'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    def call(cmd,**params):
        print(json.dumps(dict(id=1,cmd=cmd,params=params)),file=p.stdin,flush=True)
        r=json.loads(p.stdout.readline())
        if not r['ok']: raise RuntimeError(r)
        return r['result']
    try:
        print(call('load_rom',path=str(rom).replace('\\','/'),model='cgb',seed=42))
        yield call
    finally:
        p.stdin.close()
        p.wait()

def boot(rom, route, folder):
    import base64
    out=Path('work')/folder
    out.mkdir(parents=True,exist_ok=True)
    with session(rom) as call:
        for i,step in enumerate(route.split(',')):
            key,_,frames=step.rpartition(':')
            if key: call('input.press',keys=key,frames=4)
            call('run.frames',n=int(frames))
            shot=call('screen.capture')
            (out/f'{i}.png').write_bytes(base64.b64decode(shot['png_b64']))
            (out/f'{i}.oam').write_bytes(bytes.fromhex(call('mem.read',addr=0xfe00,len=160)['data']))
            for region,n in [('vram',16384),('wram',32768)]:
                (out/f'{i}.{region}').write_bytes(bytes.fromhex(call('mem.read',region=region,offset=0,len=n)['data']))
        sheet=Image.new('RGB',(640,144*(i//4+1)))
        for j in range(i+1): sheet.paste(Image.open(out/f'{j}.png'),(j%4*160,j//4*144))
        sheet.save(out/'sheet.png')
if __name__=='__main__':
    boot(next(Path('rom').glob('*.gbc')) if sys.argv[1]=='base' else Path(sys.argv[1]),*sys.argv[2:])
