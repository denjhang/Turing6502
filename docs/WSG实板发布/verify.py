"""离线检查。python verify.py <下载目录或单个 ZIP>，不解压、不访问 USB。"""
import argparse
import csv
import hashlib
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def table(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def verify(path, row, images):
    check(path.stat().st_size == int(row["字节数"]), f"文件长度异常 {path}")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    check(h.hexdigest() == row["SHA256"], f"ZIP 校验失败 {path}")
    tag = row["版本"]
    root = tag + "-hardware/"
    with ZipFile(path) as z:
        names = z.namelist()
        check(len(names) == len(set(names)) == int(row["文件数"]), path)
        label = path.stem[len(tag) + 1:]
        hardware = label == "hardware"
        index = root + ("" if hardware else label + "-") + "SHA256SUMS"
        entries = {}
        for line in z.read(index).decode("utf-8").splitlines():
            digest, name = line.split("  ", 1)
            entries[root + name] = digest
        check(set(entries) == set(names) - {index}, index)
        for name, digest in entries.items():
            check(hashlib.sha256(z.read(name)).hexdigest() == digest, name)
        if hardware:
            rom = {root + "ROM/" + a["镜像"]: a["SHA256"]
                   for a in images if a["版本"] == tag}
            check(rom == {n: d for n, d in entries.items()
                          if n.startswith(root + "ROM/")}, "ROM 位号或内容不符")
            for n in rom:
                check(z.getinfo(n).file_size == 524288, n)
            for suffix in (".net", ".py", ".md"):
                check(any(n.endswith(suffix) for n in entries), suffix)
    print("OK", path.name, len(names), "files")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--all", action="store_true", help="要求全部版本附件齐全")
    args = parser.parse_args()
    assets = {r["附件"]: r for r in table("assets.csv")}
    paths = ([args.path] if args.path.is_file() else
             sorted(args.path.glob("wsg-board-*.zip")))
    check(paths, "未找到实板发布包")
    if args.all:
        check(set(assets) == {p.name for p in paths}, "缺少附件或出现未登记的文件")
    images = table("rom.csv")
    for p in paths:
        check(p.name in assets, f"未登记或文件名已变更 {p}")
        verify(p, assets[p.name], images)


if __name__ == "__main__":
    main()
