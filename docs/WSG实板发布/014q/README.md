# WSG 014Q · 双 TLC7524 · 同步锁存

沿用缓冲中点。原网表仍保留旧控制线，现场 U5-12 与 U7-12 同网，U5-13 与 U7-13 同网，按同步批次说明区分。19 批中 14 批录音有效，独立包络仍有突发。

014Q-sync-derived.net 根据原始 Volume.net 与同步改线记录整理。原图中 U5 的两根接地线须先断开，不能将控制输出接地。

## 实验与结论

- [实板实验档案/014Q-20261221-双7524同步锁存/测试过程与结果.md](../../../实板实验档案/014Q-20261221-双7524同步锁存/测试过程与结果.md)

## 驱动入口

- [实板实验档案/014Q-20261221-双7524同步锁存/程序/sync.py](../../../实板实验档案/014Q-20261221-双7524同步锁存/程序/sync.py)

同版各批次保留自己的程序与参数。使用 Windows、Python 和 FTDI D2XX，按脚本导入安装 ftd2xx、numpy 等依赖。历史位置号仅用于定位当时的设备。核对接线、控制脚方向、ROM 和设备后再单独运行，测试会覆盖 SRAM。

## 烧录

SST39SF040，每片 524288 字节，按位号加载整片 BIN，从文件偏移 0 开始，写后回读校验。下表指纹对应归档文件，未声称从实物回读。

- [ROM/U4_SST39SF040_TEST8x32.bin](../../../实板实验档案/014-20261221-双7524音量/ROM/U4_SST39SF040_TEST8x32.bin)  
  26d1387ab046e06ad5395ccf3fb93dcbab93f843163627ccdb5d9d51754477fb
- [ROM/U6_SST39SF040_STEP0-7.bin](../../../实板实验档案/014-20261221-双7524音量/ROM/U6_SST39SF040_STEP0-7.bin)  
  c1cbbacdccc4afd58650e14df7f5f5c2cec5aaad4873f03ff7168b1558fba63a


## 原理图与网表

- [WSG-Phase-Volume-040/eda/sheet.json](../../../WSG-Phase-Volume-040/eda/sheet.json)
- [WSG-Phase-Volume-040/eda/sheet.svg](../../../WSG-Phase-Volume-040/eda/sheet.svg)
- [WSG-Phase-Volume-040/eda/Volume.json](../../../WSG-Phase-Volume-040/eda/Volume.json)
- [WSG-Phase-Volume-040/Difference/05/sync-note/014Q-sync-derived.net](../../../WSG-Phase-Volume-040/Difference/05/sync-note/014Q-sync-derived.net)
- [WSG-Phase-Volume-040/eda/Volume.net](../../../WSG-Phase-Volume-040/eda/Volume.net)

## 归档说明

按当时的实板接线和实验记录复盘，实测范围以本页与各轮测试结果为准。部分设计稿早于测试或在线上被覆盖。旧计划、旧链接和同名在线工程不能代替本包快照。实测不等于制板验收。包内 SHA256SUMS 覆盖本次归档，旧清单对应当时的目录。

不分发外部 MIDI 曲目。需要重演巴赫时，按相应 score.py 路径自备 bwv846f.mid。保留实板采集、程序和已有事件表。
