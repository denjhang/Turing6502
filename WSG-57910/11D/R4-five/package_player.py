"""Build the R4a player ZIP on Windows, then test its extracted source offline.

Run python -B package_player.py in the checkout with MinGW-w64 on PATH or
MINGW_BIN set. All generated files stay in a fresh system temporary directory.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import prepare_player

TAG = 'wsg-board-s11d-r4a'
ROOT = TAG + '-hardware'
INDEX = 'player-win64-SHA256SUMS'
README = """# WSG S11D R4a · 5CH · 4 MHz

Extract the entire ZIP first. Install the Windows x64 FTDI D2XX driver.
Use an FT232H at USB location 26 with the S11D R4a board and the 4 MHz clock.
The host cannot detect ROM versions. The hardware archive contains the wiring
and the four matching ROMs. U4-30 must be on DQ7 for R4a mute gating.

Close any earlier player, then double-click Start.cmd. The browser connects to
http://127.0.0.1:18308/ and sound comes from the board. The player defaults
to your Windows Music folder. To use another folder, set WSG_MIDI_ROOT to
its full path before launching. The archive contains no MIDI library.
Start-isolated.cmd optionally applies CPU affinity on supported 32-thread
systems. Use Start.cmd for the normal launch.

The five channels use a 210-clock scan. The register viewer keeps the raw
30 bytes. Bit 7 of each tone byte enables the wave output. K19 selects the
wave bank. This release keeps the existing Inst16 v3 volume calibration.

The prebuilt x64 executable needs no compiler. To rebuild independently,
put MinGW-w64 gcc.exe on PATH or set MINGW_BIN to the compiler directory.
Run build.cmd in R4-player. Run test-native.cmd there for offline checks.
The optional test-schedule.cmd accepts a local MIDI and a play request JSON.
Keep the 11D directory next to R4-player for the two wave tables.
"""


def stage(root):
    prepare_player.source(root)
    prepare_player.tables(root)
    player = root/'R4-player'
    # Keep the release scripts independent of the development machine.
    for script in player.glob('*.cmd'):
        lines = script.read_text(encoding='ascii').splitlines()
        lines = [line for line in lines if not line.startswith('if not defined MINGW_BIN ')]
        lines = [('if defined MINGW_BIN ' + line) if line.startswith('set "PATH=%MINGW_BIN%')
                 else line.replace(' -o s11d-player.exe', ' -s -Wl,--no-insert-timestamp -o s11d-player.exe')
                 for line in lines]
        script.write_bytes(('\r\n'.join(lines) + '\r\n').encode('ascii'))
    for suffix in ('', '-isolated'):
        (root/f'Start{suffix}.cmd').write_bytes(
            f'@echo off\r\ncall "%~dp0R4-player\\start{suffix}.cmd" %*\r\n'.encode('ascii'))
    (root/'PLAYER.md').write_bytes(README.encode('utf-8'))
    sp.run(['cmd.exe','/d','/c','build.cmd'],cwd=player,check=True)


def package(root):
    files = {p.relative_to(root).as_posix(): p.read_bytes()
             for p in sorted(root.rglob('*')) if p.is_file()}
    for name,data in files.items():
        assert Path(name).suffix in {'.cmd','.exe','.c','.h','.LICENSE','.md','.js','.html','.css','.csv','.json'}, name
        assert not re.search(rb'[A-Za-z]:\\|\\Users\\|/Users/|/home/',data,re.I), name
    assert {name for name in files if name.endswith('.json')} == {
        'R4-player/inst16-volume.json','R4-player/volume.json',
        '11D/R2/YM2163/waves.json','11D/R2/YM2163/Inst16_v3/waves.json'}
    files[INDEX] = ''.join(f'{sha256(data).hexdigest()}  {name}\n'
                           for name,data in files.items()).encode('ascii')
    path = root.parent/(TAG + '-player-win64.zip')
    with ZipFile(path,'x') as z:
        for name,data in files.items():
            z.writestr(ZipInfo(f'{ROOT}/{name}'),data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(files)
        for name,data in files.items():
            assert z.read(f'{ROOT}/{name}') == data
        z.extractall(path.parent/'verify')
    return path


def check(root):
    player = root/'R4-player'
    for path in (root/'11D').rglob('waves.json'):
        assert len(json.loads(path.read_bytes())) == 16
    assert 'S11D R4a 5CH 4 MHz' in (player/'index.html').read_text(encoding='utf-8')
    assert len((player/'S11D-R4a-frequency.csv').read_bytes().splitlines()) == 129
    exe = player/'s11d-player.exe'
    image = exe.read_bytes()
    pe = int.from_bytes(image[60:64],'little')
    assert image[pe:pe+6] == b'PE\0\0\x64\x86'
    # Rebuild solely from the extracted files. Never launch the player or open USB.
    exe.unlink()
    for cmd in ('build.cmd','test-native.cmd'):
        sp.run(['cmd.exe','/d','/c',cmd],cwd=player,check=True)
    assert exe.read_bytes() == image, 'Rebuild differs from packaged executable'


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    if not (shutil.which('gcc.exe') or os.getenv('MINGW_BIN')):
        os.environ['MINGW_BIN'] = r'D:\msys64\mingw64\bin'
    temp = Path(tempfile.mkdtemp(prefix='wsg-r4a-win64-'))
    os.environ['TEMP'] = os.environ['TMP'] = str(temp)
    print('Build directory',temp,flush=True)
    stage(temp/ROOT)
    archive = package(temp/ROOT)
    check(temp/'verify'/ROOT)
    with ZipFile(archive) as z:
        print(archive,archive.stat().st_size,'bytes',len(z.namelist()),'files')
    print('SHA256',sha256(archive.read_bytes()).hexdigest())
