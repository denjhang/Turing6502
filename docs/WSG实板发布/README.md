# WSG 面包板实测版本与下载

最新实板为 [018 S11D R4a 五通道](s11d-r4a/README.md)，4 MHz，每声部 19.048 kHz。对照版有 [018 S11D R3c 六声部](s11d-r3c/README.md)和 [017 S11D R2 Inst16 v3 Piano 四声部](s11d-r2-inst16-v3/README.md)。先用版本号定位实物，再看该行的驱动和网表。7、9、11 为历史路线名。早期统计把已有模拟后级另计，后期则把板上模拟 IC 计入，FT232H、时基和采集卡单列。

- **2、3、4、5 片** 分别从 003 或 007、008、009、011 开始。要复现标准波表的 5 片板，选择 012B。001 为单 SRAM 起点，002 为未确认有效测试音的对照。
- **7 片** 先有 015D 系列 R-2R 波形与 4066 音量，后来改为 S7 加权电阻与硬件写回。二者的 U2 接线和驱动不同。S7B 的图中另计一个缓冲器。
- **9 片路线** 的实板是 S9C，含模拟合计 10 片。**11 片路线** 包括 S11A 和异步版 S11D R2、R3c、R4a，含模拟各计 12 片。按版本配套使用 ROM 和播放器。主机改参时暂停扫描的缺陷仍保留在 S11A。
- 只收录有实物记录的接线和固件组合。相同板子连续复测放在同一个发布包，保留无声、削顶、读回失败等结果。实验编号与工程名分列，不能根据片数或在线页标题选择镜像。
- 点击版本号看归档和附件，点硬件包可直接下载。将同一版的 recordings 附件与硬件包解压到同一位置可回填录音。Git 仓库保存图纸、网表、驱动、ROM 和主要记录，体积大的录音和原始数据以 Release 附件为准。外部 MIDI 不随包分发。
- 只烧硬件包根目录 ROM 下按位号命名的文件。各版文件均为 512 KiB 的 SST39SF040 镜像，不适用于直接截断烧入 010。原始数据里的 BIN、旧参考表和 ROM-TEST 只用于复核。用编程器按实物选型并回读校验。
- [按位号下载 ROM](ROM.md) · [ROM 指纹](rom.csv) · [全部附件及校验值](assets.csv) · [离线检查下载包](verify.py) · [FT232H 开关与 GPIO 记录](../ram-pc/microstore-05/00/WSG-GPIO/README.md)

目前 30 个发布标签共 48 个附件。用 Python 3 执行 `python verify.py 下载目录` 可逐项离线检查，追加 `--all` 要求所有 48 个附件齐全。

本页文件与校验均来自归档，不新增实测。每轮结论只适用于当时的接线与程序，不能当作整板验收。重演时请在短路径解压，先关后级，核实接线与设备号。历史脚本可能在启动后直接访问硬件、覆写 SRAM 或发声。

|版本|实物或变化|实验记录|文件|结论与限制|
|---|---|---|---|---|
|[001](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-001)|1 片 · 62256 双地址读写|[001](001/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-001/wsg-board-001-hardware.zip) · [SHA256](001/SHA256SUMS)|PC 计算，SRAM 保存。5632 次读改写零错误，另有 40 组互补图案。只覆盖两个位置。|
|[002](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-002)|2 片 · SRAM 与 TLC7524 初测|[002](002/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-002/wsg-board-002-hardware.zip) · [SHA256](002/SHA256SUMS)|实板对照，未确认有效测试音。FT232H 指令日志无法证明 DAC 收到了脉冲。保留原接线和测量，勿作通过版使用。|
|[003](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-003)|2 片 · PSG3 接法单 DAC|[003](003/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-003/wsg-board-003-hardware.zip) · [SHA256](003/SHA256SUMS)|地址 0 独立读回 11268 次、发声期间 2908 次零错，录得测试音。接线按当轮第 03 页。|
|[004](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-004)|2 片 · 锁存与相位反馈|[004](004/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-004/wsg-board-004-hardware.zip) · [SHA256](004/SHA256SUMS)|沿用 003 接线。锁存和 8 位相位反馈通过，音量单调性、连续时序未通过。|
|[005](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-005)|2 片 · 反接频响|[005](005/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-005/wsg-board-005-hardware.zip) · [SHA256](005/SHA256SUMS)|数字音量有效，普通取整有平台和回落。第 03 页只取数字区，模拟端看第 04 页。此轮没有独立测量 OUT1 电压。|
|[006](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-006)|2 片 · OUT1 改接 2.5 V|[006](006/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-006/wsg-board-006-hardware.zip) · [SHA256](006/SHA256SUMS)|中心码 128 弱音异常，152 和 160 恢复。原参考图仍标 5 V，本次实物差异为 OUT1 接标称 2.5 V。|
|[007](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-007)|2 片 · 恢复 5 V 反接|[007](007/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-007/wsg-board-007-hardware.zip) · [SHA256](007/SHA256SUMS)|四组中心码升降档对照后选择五伏反接。以 pins-5V.csv 为准，第 03 页只取数字区，第 04 页取模拟接法。|
|[008](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-008)|3 片 · 374 独立保持|[008](008/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-008/wsg-board-008-hardware.zip) · [SHA256](008/SHA256SUMS)|62256、374、TLC7524。上升沿选择和保持通过，最低位弱音两次不足 12 dB。|
|[009](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-009)|4 片 · U4 查表与分时和弦|[009 009A](009/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-009/wsg-board-009-hardware.zip) · [SHA256](009/SHA256SUMS)|八组波形及锁存对照通过。009A 电脑调度三声部，份额减半约降 6 dB。尚未安装 U6。|
|[011](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-011)|5 片 · U6 固定加一写回|[010 011](011/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-011/wsg-board-011-hardware.zip) · [SHA256](011/SHA256SUMS)|010 禁写对照失败，保留现场。011 换紧夹面包板后验证 1312 次写回、1312 次禁写、41 次回绕，13120 字节零错。正式复现看 011。|
|[012](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-012)|5 片 · U6 可变步长|[012 012A](012/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-012/wsg-board-012-hardware.zip) · [SHA256](012/SHA256SUMS)|步长 0～7，波号 4 覆盖 256 种组合，3114 字节零错。012A 步长 1 和 2 实录约 440.2 与 880.4 Hz。U4 沿用 009。|
|[012B](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-012b)|5 片 · U4 标准波表|[012B](012b/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-012b/wsg-board-012b-hardware.zip) · [SHA256](012b/SHA256SUMS)|换标准波表，U6 保留。实板 37632 个相位读数零错，7 号为 37.5% 脉冲波。|
|[013](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-013)|5 片 · 三声部与单 DAC 尾音|[013 013A 013D](013/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-013/wsg-board-013-hardware.zip) · [SHA256](013/SHA256SUMS)|沿用 012B。包络实验由 PC 分时送点，U6 保留但禁用。最低档衰减音质有缺陷，127 到 128 的换码异常突出。|
|[014](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-014)|双 TLC7524 · 独立音量|[014](014/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-014/wsg-board-014-hardware.zip) · [SHA256](014/SHA256SUMS)|第二片复用 DQ。14106423 字节零错，锁存对照通过，低档偏强且大幅换档有尖峰。|
|[014A](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-014a)|双 TLC7524 · U7 接地|[014A 014B 014C 014D 014E](014a/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-014a/wsg-board-014a-hardware.zip) · [SHA256](014a/SHA256SUMS)|按 014A-GND.net，U7 第 2 脚接地。014B 为同批录音复核。初始静音改善，弱音换码突发仍明显，独立包络未通过音质验收。|
|[014F](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-014f)|双 TLC7524 · 缓冲中点|[014F 014G 014H 014I 014J 014K 014L 014M 014N 014O 014P](014f/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-014f/wsg-board-014f-hardware.zip) · [SHA256](014f/SHA256SUMS)|基图 014，现场 U7 第 2 脚接新增缓冲器输出，用户报告 2.4 V。频繁换码仍有突发。014J/K 仅留写入与采集对照，含电脑预处理，不能作为硬件独立复音证据。|
|[014Q](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-014q)|双 TLC7524 · 同步锁存|[014Q](014q/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-014q/wsg-board-014q-hardware.zip) · [SHA256](014q/SHA256SUMS)|沿用缓冲中点。原网表仍保留旧控制线，现场 U5-12 与 U7-12 同网，U5-13 与 U7-13 同网，按同步批次说明区分。19 批中 14 批录音有效，独立包络仍有突发。|
|[015C](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-015c)|双 TLC7524 与 4066 · 跟踪保持|[015C](015c/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-015c/wsg-board-015c-hardware.zip) · [SHA256](015c/SHA256SUMS)|014Q 后接 4066，D2 直达 13 脚。34 批 22848000 字节回读吻合，常通略好于短保持，长保持出现削顶。停止推进该电路。|
|[015B](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-015b)|单 TLC7524 与 4066 · 加权音量|[015B](015b/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-015b/wsg-board-015b-hardware.zip) · [SHA256](015b/SHA256SUMS)|D2 用于音量锁存，勿与 015C 接法混用。22 批回读共 14784000 字节，采集有效 11 批。同步试验后听感仍未明显改善。|
|[015D](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-015d)|7 片 · R-2R 与 4066 同沿锁存|[015D 015D1 015D2 015D3](015d/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-015d/wsg-board-015d-hardware.zip) · [SHA256](015d/SHA256SUMS)|含 W0 修复、重接和四声部钢琴。现场听感已可接受，仍有轻微杂音。PC 逐时隙送地址，U6 禁用，不代表自主合成。在线同名页已改版，以包内原图为准。|
|[S7](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s7)|7 片 · S7 加权电阻与硬件写回|[20261222-214814](s7/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s7/wsg-board-s7-hardware.zip) · [SHA256](s7/SHA256SUMS)|132 次快照均吻合，16 种步长组合通过。U6 加法、U2 保存四路相位，电脑仍负责节拍。波形幅度异常。|
|[S7B](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s7b)|7 片路线 · S7B 固定中点复测|[20261222-222849](s7b/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s7b/wsg-board-s7b-hardware.zip) · [SHA256](s7b/SHA256SUMS)|按图含中点缓冲共 8 片，数字复测正常，降速反扫仍见波形异常。没有独立测量 VMID 或确认新增缓冲器型号。|
|[S9C](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s9c)|9 片路线 · 016 S9C 四路自主循环|[20261222-233903-S9C 20261222-234348-S9C](s9c/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s9c/wsg-board-s9c-hardware.zip) · [SHA256](s9c/SHA256SUMS)|实际共 10 片，FT232H 与时钟单列。沿用 S7B 的 U4 和 U6，新增 U10。60 秒终值与 256 轮随机启停通过。锯齿频率吻合，正弦二次谐波突出，表 4～7 偏弱。|
|[S11A](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11a)|11 片路线 · 017 S11A 四声部 20 位|[20261223](s11a/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a/wsg-board-s11a-hardware.zip) · [SHA256](s11a/SHA256SUMS)|9 片数字加 3 片模拟，共 12 片。含 CLK、A2 排障和音乐实录。补接 A2 后 284 次中 282 次吻合。改参短暂停扫描，换波、音量台阶和启停扰动有记录。尚未达到制板验收。|
|[S11A R2](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11a-r2)|017 复测 · LMV358|[20261223](s11a-r2/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a-r2/wsg-board-s11a-r2-hardware.zip) · [SHA256](s11a-r2/SHA256SUMS)|修正 DQ4 和加权电阻，正弦恢复，BWV 883 赋格完整实录。沿用原 ROM，停扫和偶发回读问题保留。|
|[S11D R2](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2)|017 异步写入 · 4 MHz|[20261224](s11d-r2/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2/wsg-board-s11d-r2-hardware.zip) · [SHA256](s11d-r2/SHA256SUMS)|BWV 883 实板完成 238.3 秒，曲终双读一致。静音测试中动态步长读回 3/1536 次不符。|
|[S11D R2 Inst16 v2](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2-inst16-v2)|017 仅换 U4 · 4 MHz|[20261224](s11d-r2-inst16-v2/README.md)|[硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v2/wsg-board-s11d-r2-inst16-v2-hardware.zip) · [SHA256](s11d-r2-inst16-v2/SHA256SUMS)|16 槽逐一回读及采集。两轮切换乐器共 2,776 次 ACK，复音录音有削顶。|
|[S11D R2 Inst16 v3 Piano](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r2-inst16-v3)|017 仅换 U4 · 4 MHz|[20261225](s11d-r2-inst16-v3/README.md)|[Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r2-inst16-v3/wsg-board-s11d-r2-inst16-v3-hardware.zip) · [SHA256](s11d-r2-inst16-v3/SHA256SUMS)|纯 C 播放器、原声钢琴槽 8、起音提升 0～3 档。数字传输与包络分开验证。|
|[S11D R3c 六声部](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r3c)|018 R3c · 4 MHz|[20261228](s11d-r3c/README.md)|[Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r3c/wsg-board-s11d-r3c-hardware.zip) · [SHA256](s11d-r3c/SHA256SUMS)|六路试听，稳定性有改善。保持复测发现 CH0 步长读值异常，仍有错音及高频噪音。|
|[S11D R4a 五通道](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11d-r4a)|018 R4a · 4 MHz|[20261228](s11d-r4a/README.md)|[Windows x64 播放器](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-player-win64.zip) · [完整硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11d-r4a/wsg-board-s11d-r4a-hardware.zip) · [SHA256](s11d-r4a/SHA256SUMS)|U4-30 接 DQ7。零音量时固定波点，实板短测未再检出明显的随音高变化的残音。73 组双读一致，长时间稳定性待验证。|

## 容易混淆的实验

- 010 是 011 的失败对照。013B、013C 是离线探索，没有独立发布。014B 是已有录音分析，附在 014A。014J、014K 含主机预处理，保留其硬件日志，不据此宣称板端合成。
- 015C 先测试双 DAC 后的 4066 跟踪保持，015B 后测单 DAC 与 4066 加权音量。015D 改用纯电阻波形 DAC，三者信号用途不同。
- 名称带 derived 的网表由历史网表和实际改线说明整理，原页注释可能与实际跳线不同。005～007 的旧第 03 页仅供数字区参考。014Q、015C 的同步线按随包说明复核。
- S9、S9B、S10B 和 S11B 没有独立实板验收资料，不设发布标签。此处只列本轮补发，保留原有 WSG10 历史发布。
- R4 和 R4a 都是五通道。R4 的 U4-30 在 GROUP 上，R4a 改接 DQ7 并更换 U4、U6 两片镜像。R4 的零音量残音对照收在 R4a 的[调试记录](../../WSG-57910/11D/R4-five/runs/README.md)中。


## 拆分模块之前的整板排障

[WSG10 Carry test.2 原发布](https://github.com/denjhang/Turing6502/releases/tag/wsg10-carry-4mhz-test.2)已补充 [12 月 18 日实板记录](../bench-20261218/README.md) 和 [排障附件](https://github.com/denjhang/Turing6502/releases/download/wsg10-carry-4mhz-test.2/WSG10-Carry-test.2-bench-20261218.zip)。写回未通过，未测音频。原包包含四片 ROM、网表、五页工程与驱动。补充包所有 BIN 都是测量数据。此次保留既有标签与原始压缩包，未为它新建版本。

|文件|SHA-256|
|---|---|
|WSG10-Carry-4MHz-test.2.zip|0522af603a96f9939c2d0de1002dd703aba245789bdbf9f5a849774b2e098af2|
|WSG10-Carry-test.2-bench-20261218.zip|c6eef00b58be54446379cff52d1035916188ee4408ff271e6447e51e9a743ec0|
