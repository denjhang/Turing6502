# Turing6502 · Chiptune 分支

## [WSG 实板版本与下载](docs/WSG实板发布/README.md)

最新实板为 [018 S11D R4a 五通道](docs/WSG实板发布/s11d-r4a/README.md) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-hardware.zip)。4 MHz，每声部 19.048 kHz。五路独奏、合奏、静音与恢复已实测，零音量时固定波点为 8，保留相位累加。长时间稳定性待验证。

六声部对照 [018 S11D R3c 实验版](docs/WSG实板发布/s11d-r3c/README.md) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-hardware.zip)。4 MHz，每声部 15.873 kHz。已实板试听，仍有错音和高频噪音。

四声部对照 [017 S11D R2 Inst16 v3 Piano](docs/WSG实板发布/s11d-r2-inst16-v3/README.md) · [Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-hardware.zip)。纯 C 播放器支持 0～+3 起音调整，保留原钢琴包络。已装 v3 无需重烧。

上一版 [017 S11D R2 Inst16 v2](docs/WSG实板发布/s11d-r2-inst16-v2/README.md) · [下载硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v2/wsg-board-s11d-r2-inst16-v2-hardware.zip)。沿用 S11D R2 接线，仅更换 U4。16 种波形已逐槽回读及采集，支持播放中切换乐器、分段选波和手绘包络。复音采集仍有削顶。

标准八波形版 [017 S11D R2](docs/WSG实板发布/s11d-r2/README.md) · [下载硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2/wsg-board-s11d-r2-hardware.zip)。4 MHz 四声部，按固定节拍扫描，主机异步改参。实板完成 BWV 883 赋格，曲终双读一致。保留动态读回偶发异常的记录。

[017 S11A R2](docs/WSG实板发布/s11a-r2/README.md)。修正 DQ4、加权电阻并更换 U8 后完成 BWV 883 四声部赋格，[下载实板录音](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a-r2/wsg-board-s11a-r2-recordings-1.zip)。曲终双读一致，原录有削波。

[017 S11A 首测](docs/WSG实板发布/s11a/README.md)。四声部 20 位，补接 A2 后 284 次中 282 次吻合，改参仍会暂停扫描。按实物查找 [5 片标准波表](docs/WSG实板发布/012b/README.md)、[7 片 R-2R](docs/WSG实板发布/015d/README.md)、[7 片硬件写回](docs/WSG实板发布/s7/README.md) 和 [016 S9C](docs/WSG实板发布/s9c/README.md)。

**开发中**　[017 S11B 异步参数访问](WSG-57910/11B/README.md)仅做过离线验证，不列入实板发布。D7、C7 方向有变化，不能向 S11A 实板运行 S11B 程序。

## Phase5 第 02 页 · 单片 SRAM 实板通过

2026-12-18，用户报告接线约 10 分钟。FT232H 直连一片 SRAM，PC 计算后写回，两个地址轮换做累加和对照，5632 次读改写零错误。验证范围限本次接线的两个位置和 8 位读写。

[实板实验档案](实板实验档案/README.md) · [测试过程](实板实验档案/001-20261218-单片SRAM/测试过程.md) · [测试结果](实板实验档案/001-20261218-单片SRAM/测试结果.md) · [原理图](实板实验档案/001-20261218-单片SRAM/01-原理图/SRAM.pdf) · [单页网表](实板实验档案/001-20261218-单片SRAM/02-网表/SRAM.net)

## WSG10 Carry · 4 MHz · test.2

[设计问答：从 161、WSG10 到 YM2413](docs/WSG10到YM2413设计问答.md)　从写入 C4 开始，逐步解释相位、读回、微时序和上电风险。

[预发布包](https://github.com/denjhang/Turing6502/releases/tag/wsg10-carry-4mhz-test.2) · [烧录和分段检查](WSG/eda/Carry/README.md) · [新版原理图](WSG/eda/Carry/WSG10.json) · [接线表](WSG/eda/Carry/pins.csv)

U14 现为 TLC7524，U15 为 MCP6002。U3、U8、U12 更新。仍有上电四态仿真反例，未实测。以下 MARK 资料仅用于旧版对照。

## WSG10 MARK · 4 MHz 历史版

[下载预发布包](https://github.com/denjhang/Turing6502/releases/tag/wsg10-mark-4mhz-test.1) · [五页原理图](WSG/eda/MARK/WSG10.json) · [逐脚接线](WSG/eda/MARK/pins.csv) · [烧录说明](WSG/eda/MARK/README.md) · [仿真记录](WSG/eda/MARK/simulation.txt)

本版采用 MARK 上升沿锁存，U3、U5 必须配套更新。上电初态和进位偏斜压力测试仍有失败，尚未完成整板实测。旧版面包板视图与 Bench-Analog 资料只用于对照。

复现时按下文准备原始 PROM。在 WSG 目录依次运行 `python eda/MARK/verify.py`、`python test_read.py`、`python test_wsg10.py`、`python sim/mark.py`。前两项总线回归使用旧时序基线，最后一项才读取 MARK 网表并生成 build/mark 下的四片镜像。请勿把 flash 目录的基线镜像直接当成 MARK 烧录文件。

[返回 TTL CPU 主线](https://github.com/denjhang/Turing6502/tree/main) · [七个上游项目复现报告](研究报告.md) · [相位累加验算](docs/psg/相位累加.md)

**把 Turing 6502 的 ROM 查表思路用到分立音乐芯片上。**

一片 Flash 可以存波形，也可以存“给定当前相位、音高和进位，下一步应该输出什么”。这里把两种用途放在一起研究，目标是用手头的 74 系列逻辑、SST39SF040 和 7524 做出能在面包板上演奏、能读回验算的音源。

[8 秒试听](demo/preview.wav) · [28 条实板记录](docs/psg/README.md) · [121 集课程笔记](docs/course/目录.md) · [验收标准](docs/psg/验收标准.md)

![旧版 PSG 实板全景，录像第 10 条 30.72 秒](docs/psg/frames/10-30.72.jpg)

上图来自[早期 PSG 演示](docs/psg/notes/10.md)。当时 PC 播放器已经能同时安排旋律和噪声鼓点。下文的 ROM 相位实验和 WSG 设计是后续工作，尚未取得整板实测结论。

## 一片 ROM 能算什么

[Dr Matt Regan 的课程](https://www.youtube.com/@DrMattRegan)和 [Turing6502 的公开工程](https://github.com/Turing6502)给出的启发是将状态和输入拼成地址，在 ROM 中预先写好动作和后继状态。用在音源上，可以分步做加法、选波形、译码和排时序。寄存器或 SRAM 保存正在变化的状态。表越宽、并行输出越多，越容易受引脚数和访问时间限制。

用 Python 3.10 或更新版本运行下面的例子。仅用标准库，不访问 USB 和烧录器，无需游戏 ROM。

```sh
python demo/rom_voice.py
```

[演示程序](demo/rom_voice.py)生成 `out/demo.bin` 和 `out/demo.wav`。一张 512 KiB 表，每次读出一个字节。四次读取把 16 位相位从低到高加完，第四次同时给出当前相位的 3 位音频。每秒切换一种音色，前四秒依次为正弦、三角、锯齿和方波。试听副本做了去直流和短淡入淡出。

|引脚|作用|
|---|---|
|A0–3、A4–7|旧相位和频率增量的当前四位|
|A8、A9–10|进位输入和分段编号，最低段忽略进位|
|A11–13、A14–17、A18|音色页、旧相位前一段、发声使能|
|D0–3、D4|当前段的和、进位输出|
|D5–7|最后一段读出波形码，其他时间输出静音中心码 4|

32 kHz 采样时，440 Hz 对应增量 901，实际约 439.94 Hz。四次查表每秒最少需要 128000 次读取，还需安排外部寄存、选通和写回。程序将 12288 组结果与直接加法和波形函数比较。**一片仅指演示用的查找表。** 相位、进位、增量寄存器、四步时序、输出锁存与 DAC 都要另外实现。

## 从实物到新设计

|阶段|已有证据|可以复查的内容|
|---|---|---|
|PSG 实板|CJMCU FT232H 桥接，多片 161 分频与寻址，SST39SF010 或 040 存波形，7524 输出|[第 07 条同音换波](docs/psg/notes/07.md) 的实录约 520.6 Hz，与 4 MHz ÷ 30 ÷ 256 一致。两种 Flash 的高位地址和速度分别核对|
|循环 PCM|拍到手动操作，录音有连击和重音分组。旧库追到 rev.e3|[第 01 条](docs/psg/notes/01.md) · [声音复核](docs/psg/声音复核.md)。录音无法唯一确定烧录镜像|
|WSG 实验|四张查找表分别负责主机命令、时序、写回和音频。SRAM 保存状态|[查表生成器](WSG/flash/pack.py) · [读回测试](WSG/test_read.py) · [布线](WSG/board/jumpers.csv)。当前草图共 18 片 IC、327 根跳线，WSG10 是实验名称|
|装板判断|**不通过，禁止照草图整板接线**|[实测边界](docs/psg/实测边界.md) · [时基和规模](docs/psg/实板规模与验收.md)。数字模型不能证明接收端时序、电气裕量或模拟输出|

## 复查 WSG 模型

不接硬件也能核对四块 MB-102 的占孔与连接，脚本同时注入重孔、遮挡、开路和短路检查能否检出。

```sh
python WSG/board/audit.py
```

完整 WSG 仿真以原始 PROM 为基准。自行准备各 256 字节的 `WSG/prom/82s126.1m` 和 `WSG/prom/82s126.3m`。加载器检查 SHA-256。以下命令在 Windows、Python 和 OSS CAD Suite 的 Icarus Verilog 下测试。默认工具路径为 `D:/Program Files/oss-cad-suite`，其中调用 Icarus 的四条命令支持 `--suite` 指定目录。

```sh
python WSG/run.py
python WSG/test_spfm.py
python WSG/test_wsg10.py
python WSG/test_phase.py
python WSG/test_read.py
python WSG/board/build.py
```

最后一步使用前面的读回轨迹和四张生成表，生成本地 3D 页面 `WSG/board/index.html`。可按芯片筛选和逐根查看，左键平移，滚轮缩放。公开版用几何模型表示 USB-C 模块。仿真中的 SPFM 测试不代表已接入实际播放器。

## 资料与来源

- [旧库逐份核对](docs/psg/资料核对.md)和[上位机与硬件](docs/psg/硬件与控制.md)对应 [74HC-Chiptune](https://github.com/denjhang/74HC-Chiptune)。归档副本包含工作区版本。哈希表记录原始本地文件，公开文本部分路径做了脱敏。
- [课程可行性评估](docs/course/逐项评估.md)、[图灵机与 ZX 48K](docs/course/ZX48.md)和[七个上游仓库版本](manifest.csv)。视频时间码指向原作者平台，课程代码链接固定到归档时的提交。
- 克隆后打开 [暗色笔记首页](docs/psg/README.html)。修改 Markdown 后运行 `python tools/docs.py` 重建阅读页。完整视频、第三方工程压缩包、原始游戏 ROM 和本机库存留在离线档案中。
- 三维查看器使用 [Three.js](WSG/board/three.LICENSE)。面包板网格由[几何脚本](WSG/board/grid.py)生成，孔位对照过 Chip Hippo 模型。
