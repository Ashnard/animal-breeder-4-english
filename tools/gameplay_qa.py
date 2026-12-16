"""Cold-boot gameplay route, menus, save and reload checks with screenshots."""
import base64, json, subprocess
from contextlib import contextmanager
from pathlib import Path
from build import build, OUT, ROOT
from qa import PLAYER

OUTDIR = ROOT / 'work/qa/screens'

@contextmanager
def emu(path, sav=None):
    cmd = ['docker', 'run', '--rm', '-i', '--network', 'none',
           '-v', f'{Path.cwd()}:/src:ro', '-w', '/src', 'gcc:14-bookworm',
           'gbemu-cli/build/gbemu']
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def call(cmd, **params):
        print(json.dumps(dict(id=1, cmd=cmd, params=params)), file=p.stdin, flush=True)
        r = json.loads(p.stdout.readline())
        if not r['ok']:
            raise RuntimeError(r)
        return r['result']
    try:
        params = dict(path=str(path).replace('\\', '/'), model='cgb', seed=42)
        if sav is not None:
            params['sav'] = str(sav).replace('\\', '/')
        call('load_rom', **params)
        yield call
    finally:
        p.stdin.close()
        p.wait()

def cap(call, name):
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / f'{name}.png').write_bytes(base64.b64decode(call('screen.capture')['png_b64']))

def press(call, key, wait=50):
    call('input.press', keys=key, frames=4)
    call('run.frames', n=wait)

def run_route(call, route):
    for step in route.split(','):
        key, _, frames = step.rpartition(':')
        if key:
            call('input.press', keys=key, frames=4)
        call('run.frames', n=int(frames))

def check():
    build()
    OUTDIR.mkdir(parents=True, exist_ok=True)
    prefix = (PLAYER + ',a:50' * 126 +
              ',a:120,start:60,a:120,a:120,a:120,a:120,a:120,a:120')
    route = prefix + ',a:50' * 18 + ',down:50,a:50' + ',a:60' * 45
    rel = OUT.resolve().relative_to(Path.cwd().resolve())
    with emu(rel) as call:
        run_route(call, route)
        call('run.frames', n=500)
        for _ in range(8):
            press(call, 'a', 50)
        cap(call, 'main_menu')
        call('snapshot.save', name='main')
        # Data -> Animal data sheet
        press(call, 'down', 30)
        press(call, 'down', 30)
        press(call, 'a', 60)
        cap(call, 'data_menu')
        press(call, 'a', 100)
        cap(call, 'animal_sheet')
        # Save from the main menu.
        call('snapshot.load', name='main')
        for _ in range(3):
            press(call, 'down', 30)
        cap(call, 'save_menu')
        press(call, 'a', 80)
        cap(call, 'save_slot')
        press(call, 'a', 80)
        cap(call, 'save_confirm')
        press(call, 'a', 80)
        cap(call, 'save_done')
        sram = bytes.fromhex(call('mem.read', region='cart_ram', offset=0, len=32768)['data'])
        if not any(sram):
            raise AssertionError('battery RAM empty after save')
        save_path = ROOT / 'work/qa/save.sav'
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_bytes(sram)
    with emu(rel, sav='work/qa/save.sav') as call:
        call('run.frames', n=540)
        press(call, 'start', 60)
        press(call, 'down', 30)
        press(call, 'a', 100)
        cap(call, 'reload_title_menu')
        press(call, 'a', 100)
        cap(call, 'reload_save_list')
        press(call, 'a', 120)
        cap(call, 'reload_confirm')
        press(call, 'a', 120)
        cap(call, 'reload_loaded')
        press(call, 'a', 60)
        cap(call, 'reload_action_menu')
    print('PASS: gameplay cold-boot menus and save/reload screenshots captured')

if __name__ == '__main__':
    check()
