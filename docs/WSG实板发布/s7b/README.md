# WSG S7B · 7 片路线 · S7B 固定中点复测

按图含中点缓冲共 8 片，数字复测正常，降速反扫仍见波形异常。没有独立测量 VMID 或确认新增缓冲器型号。



## 实验与结论

- [WSG-57910/board/20261222-222849/测试过程与结果.md](../../../WSG-57910/board/20261222-222849/测试过程与结果.md)

## 驱动入口

- [WSG-57910/seven.py](../../../WSG-57910/seven.py)

同版各批次保留自己的程序与参数。使用 Windows、Python 和 FTDI D2XX，按脚本导入安装 ftd2xx、numpy 等依赖。历史位置号仅用于定位当时的设备。核对接线、控制脚方向、ROM 和设备后再单独运行，测试会覆盖 SRAM。

## 烧录

SST39SF040，每片 524288 字节，按位号加载整片 BIN，从文件偏移 0 开始，写后回读校验。下表指纹对应归档文件，未声称从实物回读。

- [ROM/U4_7_015D.bin](../../../WSG-57910/ROM-TEST/U4_7_015D.bin)  
  4a942bbed9003a2f41198660bcbb155c05c529e8ebd2af23d10f5ffb42bd5f5f
- [ROM/U6_7_012.bin](../../../WSG-57910/ROM-TEST/U6_7_012.bin)  
  c1cbbacdccc4afd58650e14df7f5f5c2cec5aaad4873f03ff7168b1558fba63a


## 原理图与网表

- [WSG-57910/7B-VMID/01/sheet.json](../../../WSG-57910/7B-VMID/01/sheet.json)
- [WSG-57910/7B-VMID/01/sheet.svg](../../../WSG-57910/7B-VMID/01/sheet.svg)
- [WSG-57910/7B-VMID/native.json](../../../WSG-57910/7B-VMID/native.json)
- [WSG-57910/7B-VMID/native.net](../../../WSG-57910/7B-VMID/native.net)

## 归档说明

按当时的实板接线和实验记录复盘，实测范围以本页与各轮测试结果为准。部分设计稿早于测试或在线上被覆盖。旧计划、旧链接和同名在线工程不能代替本包快照。实测不等于制板验收。包内 SHA256SUMS 覆盖本次归档，旧清单对应当时的目录。
