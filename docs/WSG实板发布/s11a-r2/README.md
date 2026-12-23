# WSG 017 S11A R2 · 实板调试里程碑

2026-12-23 · [GitHub 发布](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11a-r2) · [硬件包](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a-r2/wsg-board-s11a-r2-hardware.zip) · [复测和赋格原录](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a-r2/wsg-board-s11a-r2-recordings-1.zip) · [纯锯齿长曲原录](https://github.com/denjhang/Turing6502/releases/download/wsg-board-s11a-r2/wsg-board-s11a-r2-recordings-2.zip) · [校验值](SHA256SUMS)

**本次保存的是已经演奏完整赋格的面包板状态。** 4 MHz、四声部、20 位相位，数字 9 片加模拟 3 片，桥、时基和采集卡单列。R2 为复测档案版本，沿用 [S11A 首版](https://github.com/denjhang/Turing6502/releases/tag/wsg-board-s11a) 的 U4、U6、U10、U13 镜像和接口。已经烧好 S11A 的板无需重烧。原图 U8 标 MCP6002，本次实板用 LMV358 转 DIP8。U11 实装型号未重新确认。

## 先听再查

将三个附件解压到同一目录。进入 WSG-57910/board/20261223-222738-S11A-Hewitt883，先听 B-piano/Hewitt883.wav，再对比 A-saw/Hewitt883.wav 的开头。B 版是 207.42 秒实板原录，1,539 次满档起音。四路曲终步长均符合预期，两次回读一致，收尾静音通过。原录有削波，适合留作演奏和故障对照。

- [赋格演奏、音色参数及复现条件](../../../WSG-57910/board/20261223-222738-S11A-Hewitt883/测试过程与结果.md) · [曲终双读](../../../WSG-57910/board/20261223-222738-S11A-Hewitt883/B-piano/result.json)
- [前奏曲与赋格纯锯齿对照](../../../WSG-57910/board/20261223-222217-S11A-LMV358-BWV883/测试过程与结果.md) · [欢乐颂曲终检查](../../../WSG-57910/board/20261223-221928-S11A-LMV358-Ode/result.json)
- [原生图纸](../../../WSG-57910/11A/WSG_017_S11A.json) · [数字页](../../../WSG-57910/11A/01/sheet.svg) · [模拟页](../../../WSG-57910/11A/02/sheet.svg) · [网表](../../../WSG-57910/11A/WSG_017_S11A.net) · [引脚](../../../WSG-57910/11A/pins.csv) · [驱动](../../../WSG-57910/11A/host.py)
- [实板纠错全过程](../../S11A实板纠错记录.md) · [从电阻倒查 DAC](../../s11a/从电阻倒查DAC.md)

## 本次发现

|现象|定位和复测|
|---|---|
|波形 0/1 和 2/3 分别听不出区别|重接加权电阻后仍复现。修正 DQ4 后两对均可区分。|
|正弦像高了八度、方波很弱|SA5532P 在这块板上中码跟随，零码输入约 0 V、输出约 3.9 V。改用 LMV358 后，中码两端约 2.3 V，满码均超过 4.4 V。正弦主峰由 880 回到 440 Hz，二次谐波相对基波从 +13.44 降至 −34.70 dB。供电也发生变化。|
|偶发读回异常|现场不同位置报告 4.9～3.8 V。禁写后曾出现 DQ5 清位，分段复测未复现。换片首扫 22/23，补测 3/3。欢乐颂曲终备用地址 24、25 异常。没有同步供电及 WE# 波形，原因未定。|
|仍需验证|音量高档压缩、写参短暂停扫和采集削波仍有记录。整曲成功只确认本次路径与终值，未做逐线通断和长期稳定性验收。|

## 复核

只用硬件包根目录 ROM 下的四个 512 KiB SST39SF040 文件烧录。ROM-TEST 为构建参照。离线执行 `python -B WSG-57910/11A/verify.py` 核对图纸、网表与镜像。实板脚本会改写 SRAM 和发声，勿在其他版本上运行。外部 MIDI、个人路径和逐音命令不公开。硬件包内本轮的 9 组日志已去除本机绝对路径，历史轮次见首版。
