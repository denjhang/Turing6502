# WSG 015C · 双 TLC7524 与 4066 · 跟踪保持

014Q 后接 4066，D2 直达 13 脚。34 批 22848000 字节回读吻合，常通略好于短保持，长保持出现削顶。停止推进该电路。

从五页存档提取第 01 和 05 页，排除三个未接入的备选电路。原图标注保留，按现场两根同步跳线整理 015C-sync-derived.net，已逐脚比对第 05 页。仅用跟踪保持组。

## 实验与结论

- [实板实验档案/015-4066两种接法/015C实测.md](../../../实板实验档案/015-4066两种接法/015C实测.md)

## 驱动入口

- [实板实验档案/015-4066两种接法/程序/bench.py](../../../实板实验档案/015-4066两种接法/程序/bench.py)

同版各批次保留自己的程序与参数。使用 Windows、Python 和 FTDI D2XX，按脚本导入安装 ftd2xx、numpy 等依赖。历史位置号仅用于定位当时的设备。核对接线、控制脚方向、ROM 和设备后再单独运行，测试会覆盖 SRAM。

## 烧录

SST39SF040，每片 524288 字节，按位号加载整片 BIN，从文件偏移 0 开始，写后回读校验。下表指纹对应归档文件，未声称从实物回读。

- [ROM/U4_SST39SF040_TEST8x32.bin](../../../实板实验档案/014-20261221-双7524音量/ROM/U4_SST39SF040_TEST8x32.bin)  
  26d1387ab046e06ad5395ccf3fb93dcbab93f843163627ccdb5d9d51754477fb
- [ROM/U6_SST39SF040_STEP0-7.bin](../../../实板实验档案/014-20261221-双7524音量/ROM/U6_SST39SF040_STEP0-7.bin)  
  c1cbbacdccc4afd58650e14df7f5f5c2cec5aaad4873f03ff7168b1558fba63a


## 原理图与网表

- [WSG-Phase-Volume-040/Difference/05/015C-pages-01-05.json](../../../WSG-Phase-Volume-040/Difference/05/015C-pages-01-05.json)
- [WSG-Phase-Volume-040/Difference/05/sheet.json](../../../WSG-Phase-Volume-040/Difference/05/sheet.json)
- [WSG-Phase-Volume-040/Difference/05/sheet.svg](../../../WSG-Phase-Volume-040/Difference/05/sheet.svg)
- [WSG-Phase-Volume-040/Difference/05/015C-sync-derived.net](../../../WSG-Phase-Volume-040/Difference/05/015C-sync-derived.net)

## 归档说明

按当时的实板接线和实验记录复盘，实测范围以本页与各轮测试结果为准。部分设计稿早于测试或在线上被覆盖。旧计划、旧链接和同名在线工程不能代替本包快照。实测不等于制板验收。包内 SHA256SUMS 覆盖本次归档，旧清单对应当时的目录。
