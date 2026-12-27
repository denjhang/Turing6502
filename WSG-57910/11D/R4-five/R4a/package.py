"""Build the complete R4a hardware release from local files, without touching USB."""
import argparse
import ast
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
R4 = HERE.parent
S11D = R4.parent
WSG = S11D.parent
ROOT = 'wsg-board-s11d-r4a-hardware'
IMAGES = {
    4: (HERE / 'ROM/U4_R4a_5CH_4MHz_Mute8_SST39SF040.bin',
        'f90bb98d3c7ced093d99353b2e7fd15d5dcd7938255c1d87e563fc9821c9e55b'),
    6: (HERE / 'ROM/U6_R4a_5CH_4MHz_Mute8_SST39SF040.bin',
        'a7f4a8a569428396d0be9daca3481211851f125fea8901e7a82676940a834658'),
    10: (R4 / 'candidate/U10_R4_5CH_4MHz_Inst16v3_OFFLINE_SST39SF040.bin',
         '903ad133b80fa1e522df1112085fde0de16c8597a9dfc9b2fcc91a3f858c083d'),
    13: (S11D / 'R3c/ROM/U13_WSG018_R3c_6CH_4MHz_Inst16v3_SST39SF040.bin',
         '29f320d7e4681fa41bdaac212262ac9b5470b34fe4fb993c6786dc3d430d19a7'),
}

README = """# WSG 018 S11D R4a · 五声部 · 4 MHz

数字区 9 片，模拟区 3 片。每路 20 位相位，16 个波形槽，32 点 × 4 位。每槽 42 拍，每帧 210 拍，每声部更新率约 19.048 kHz。零音量时 U6 清除音色字节的 DQ7，U4 将波点固定为 8，相位继续累加。音量 1～15 沿用 R4 的波表。

## 烧录与接线

断开板电源和 USB 后再操作。[完整工程](EDA/project.json) · [数字页](EDA/01/sheet.svg) · [模拟页](EDA/02/sheet.svg) · [合并网表](EDA/derived.net) · [逐脚表](pins.json)

|当前硬件|本次烧录|保留原片|
|---|---|---|
|按 R4a 图新装|U4、U6、U10、U13|无|
|R3c 六声部|U4、U6、U10|U13|
|R4 五声部|U4、U6|U10、U13|
|已经装好 R4a|无需重复烧录|全部|

用 ROM 目录内与位号对应的 SST39SF040 镜像，每片从 0x00000 烧至 0x7FFFF，共 524288 字节。烧录后比对反读文件和 [SHA256SUMS](SHA256SUMS)。U10 沿用 R4，U13 沿用 R3c，两片在发布包内统一改名，内容不变。U4 与 U6 需成对更新。

从 R4 或 R3c 升级，只将 U4-30 从 GROUP 改到 DQ7。断电后核对两网互不相连。若原 GROUP 经过 U4-30 串接，先恢复余下三点间的连通。实际跳线数取决于原来的串接。DQ7 任选一个空闲同网孔接入。复查 U6 已插好、U6-31 接 +5 V。FT232H 的 D7、C7 和模拟区均不改。

|网络|全部接点|
|---|---|
|GROUP|U12-19、U10-1、U2-1|
|DQ7|U2-19、U3-18、U6-21、U4-30|

## 测试

五次实板短测共 21531 笔握手，73 组五路双读符合预期。零音量对照未见旧版随音高移动的突出残音。两次采集增益未经校准，不能据此确定绝对降噪量。长时间播放稳定性仍待验证。[实板记录和失败样例](runs/R4a.md) · [离线数字验证](offline.txt) · [时序估算](timing.txt)

使用配套五声部播放器。主机访问 CH0～4，地址组步长仍为 6，访问 CH5 会等不到 ACK。主机写 7 位音色参数，原始回读 bit7 表示音量非零。例如写 41h 读 C1h，写 40h 读 40h。

实板重测需 Windows、Python 3.10 以上、FTDI D2XX、ftd2xx、numpy 和 USB PnP Audio Device 双声道采集卡。先退出播放器，确保独占 FT232H。下列命令会重置五路参数。将示例中的 26 改为本机 FT232H 的 USB 位置，在解压目录运行。

    python -B tools/check_after.py --r4a-location 26 --sound
    python -B tools/levels.py --r4a-location 26
    python -B tools/tones_five.py --r4a-location 26 --volume 2

第一条先查禁写 ACK，再依次开关各路，最后检查零音量。去掉 --sound 可跳过方波发声。第二条固定 CH2 步长切换音量，第三条测五路正弦。新录音和日志保存在 runs 下。历史 WAV、音乐和播放器不在硬件包内。

[对应源码和 ROM 生成程序](https://github.com/denjhang/Turing6502/tree/wsg-board-s11d-r4a/WSG-57910/11D/R4-five/R4a) · [下载五声部播放器](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r4a)
"""


def require(condition, label):
    if not condition:
        raise ValueError(label)


def text(path):
    return path.read_text(encoding='utf-8-sig')


def rom_files():
    for u, (source, digest) in IMAGES.items():
        data = source.read_bytes()
        require(len(data) == 524288 and sha256(data).hexdigest() == digest, source)
        name = source.name if u in (4, 6) else f'U{u}_R4a_5CH_4MHz_SST39SF040.bin'
        yield 'ROM/' + name, data


def eda_files():
    folder = HERE / 'EDA'
    project = json.loads(text(folder / 'project.json'))
    require('R4a' in project['title'] and '5CH' in project['title'] and
            len(project['schematics']) == 2, 'Expected two R4a 5CH sheets')
    pins = json.loads(text(HERE / 'pins.json'))
    nets = {name: sorted(p for p, n in pins.items() if n == name)
            for name in sorted(set(pins.values()) - {'NC'})}
    expected = ''.join('(\n' + n + '\n' + '\n'.join(ps) + '\n)\n' for n, ps in nets.items())
    require(len(pins) == 348 and len(nets) == 90 and
            set(nets['GROUP']) == {'U12-19', 'U10-1', 'U2-1'} and
            set(nets['DQ7']) == {'U2-19', 'U3-18', 'U6-21', 'U4-30'}, 'R4a pin mismatch')
    require(text(folder / 'derived.net') == text(HERE / 'candidate.net') == expected, 'Netlist mismatch')
    for page, sheet in enumerate(project['schematics'], 1):
        page_dir = folder / f'{page:02}'
        require(json.loads(text(page_dir / 'sheet.json')) == sheet['dataStr'], page_dir)
        for name in ('sheet.json', 'sheet.svg', 'nets.json', 'bom.json'):
            yield f'EDA/{page:02}/{name}', (page_dir / name).read_bytes()
    for name in ('project.json', 'derived.net', 'check.py', 'native.net'):
        if name == 'native.net' and not (folder / name).is_file():
            continue
        yield 'EDA/' + name, (folder / name).read_bytes()


def definitions(path, *names):
    """Take only the shared driver definitions, never the historical board entry points."""
    source = text(path)
    lines = source.splitlines()
    nodes = {n.name: n for n in ast.parse(source).body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    for name in names:
        item = nodes[name]
        first = item.decorator_list[0] if item.decorator_list else item
        yield '\n'.join(lines[first.lineno - 1:item.end_lineno]) + '\n'


def tools():
    # Keep pack()'s address stride of six. Five.req rejects the unscanned voice.
    common = ['from contextlib import contextmanager\nfrom time import monotonic\nimport time\n',
              *definitions(WSG / '11B/bench.py', 'transport'),
              *definitions(S11D / 'R3/bench_r3.py', 'low', 'high', 'pack', 'R3'),
              *definitions(S11D / 'R3c/check_board.py', 'guard')]
    yield 'tools/check_board.py', '\n'.join(common).encode()
    capture = WSG / 'board/20261223-171814-S11A-Resistor/player/capture.py'
    yield 'tools/capture.py', text(capture).encode()
    for path in (HERE / 'check_after.py', HERE / 'levels.py', HERE / 'observe.py',
                 R4 / 'bench_five.py', R4 / 'tones_five.py', R4 / 'zero_volume.py', R4 / 'analyze_five.py'):
        s = re.sub(r'^sys\.path\.insert\(.*\)\n', '', text(path), flags=re.M)
        s = s.replace('HERE = Path(__file__).resolve().parent\n', 'HERE = Path(__file__).resolve().parents[1]\n')
        if path.name == 'bench_five.py':
            # Use the actual release ROMs and remove the old R4 stress-test CLI.
            require('\ndef run(' in s, path)
            s = s.split('\ndef run(')[0].replace(', STRESS', '')
            hashes = [(u, h) for u, (_, h) in IMAGES.items()]
            s, count = re.subn(r'for u,h in \[.*?\]:', f'for u,h in {hashes}:', s, count=1, flags=re.S)
            require(count == 1, 'Unrecognized ROM check')
            s = s.replace("HERE/'candidate'", "HERE/'ROM'").replace('candidate/words.json', 'words.json')
            s = s.replace('R4 only, R3c wiring.', 'R4a only, U4-30 on DQ7.')
        if path.name == 'zero_volume.py':
            s = s.split("\nif __name__==")[0]
        s = s.replace("revision='R4'", "revision='R4a'").replace('r4-location', 'r4a-location')
        s = s.replace('R4 board', 'R4a board').replace('real R4.', 'real R4a.')
        s = s.replace('args.r4_location', 'args.r4a_location')
        yield 'tools/' + path.name, s.encode()


def evidence():
    # Explicit run IDs exclude unrelated local captures and any future bench work.
    runs = R4 / 'runs'
    ids = ['012100-r4a-gate', '012132-r4a-observe', '012716-r4a-levels',
           '004722-r4-mute', '005149-r4-park']
    passed = ['012542-r4a-gate', '012546-r4a-mute', '012612-r4a-tones',
              '012632-r4a-tones', '012738-r4a-levels']
    transactions = checks = 0
    for key in ids + passed:
        path = runs / f'20261228-{key}.jsonl'
        rows = [json.loads(line) for line in text(path).splitlines()]
        if key in passed:
            require(rows[0]['board'] == 'R4a' and rows[-1]['stage'] == 'complete' and
                    rows[-2]['zero_verified'] and rows[-2]['clear_ack'], path)
            transactions += rows[-2]['transactions']
            for row in rows:
                if 'reads' in row:
                    require(len(row['expected']) == 5 and row['reads'] == [row['expected']] * 2, path)
                    checks += 1
        yield 'runs/' + path.name, path.read_bytes()
        if key.endswith(('mute', 'park', 'tones', 'levels')):
            for suffix in (['.csv'] if key.startswith('012716') else ['.csv', '.txt']):
                report = path.with_suffix(suffix)
                yield 'runs/' + report.name, report.read_bytes()
    require((transactions, checks) == (21531, 73), 'Unexpected R4a test totals')
    note = text(runs / 'R4a.md').replace('../R4a/', '../')
    note = note.replace('README.md#零音量残音排查', '20261228-004722-r4-mute.txt')
    for name in ('check_after.py', 'levels.py', 'tones_five.py'):
        note = note.replace('../' + name, '../tools/' + name)
    yield 'runs/R4a.md', note.encode()


def archive(files):
    sums = []
    for name, data in sorted(files.items()):
        if not name.endswith('.bin'):
            source = data.decode('utf-8-sig')
            require(not re.search(r'\b[A-Za-z]:[\\/]|/(?:Users|home)/', source), f'Local path in {name}')
            if name.endswith('.py'):
                compile(source, name, 'exec')
        sums.append(f'{sha256(data).hexdigest()}  {name}\n')
    files = {**files, 'SHA256SUMS': ''.join(sums).encode()}
    result = BytesIO()
    with ZipFile(result, 'w') as z:
        for name, data in sorted(files.items()):
            info = ZipInfo(ROOT + '/' + name, (2026, 12, 28, 0, 0, 0))
            info.create_system = 3
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(result) as z:
        require(z.testzip() is None and all(z.read(ROOT + '/' + n) == d for n, d in files.items()),
                'ZIP validation failed')
    return result.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path.cwd() / (ROOT + '.zip'))
    out = parser.parse_args().output
    require(out.suffix.lower() == '.zip', 'Output must be a ZIP file')
    files = {'README.md': README.encode()}
    for name in ('pins.json', 'candidate.net', 'offline.txt', 'timing.txt', 'fault_probe.txt'):
        files[name] = (HERE / name).read_bytes()
    for name in ('piano.csv', 'words.json'):
        files[name] = (R4 / 'candidate' / name).read_bytes()
    for collect in (rom_files, eda_files, tools, evidence):
        files.update(collect())
    data = archive(files)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(out.resolve(), len(files) + 1, 'files', len(data), 'bytes', sha256(data).hexdigest())


if __name__ == '__main__':
    main()
