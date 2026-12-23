#!/usr/bin/env python3
"""Install the iKuai IK-C90 adaptation into an OpenWrt 25.12 source tree.

Usage:
    python3 scripts/install_into_openwrt.py /path/to/openwrt

Idempotent, creates .bak.ik-c90 backups before modifying existing files.
Only inserts into the right function/case; never runs a build or flash.
"""

import os
import re
import shutil
import sys

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def backup(path):
    bak = path + ".bak.ik-c90"
    if not os.path.exists(bak):
        shutil.copy2(path, bak)
        print("  backup ->", bak)


def insert_before_default(path, snippet, marker, func_name=None):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if marker in text:
        print("  skip (already present):", path)
        return

    lines = text.splitlines(True)
    start = 0
    end = len(lines)
    if func_name:
        pat = re.compile(r"^" + re.escape(func_name) + r"\s*\(\)")
        matches = [i for i, l in enumerate(lines) if pat.match(l)]
        if not matches:
            raise RuntimeError("function %s() not found in %s" % (func_name, path))
        start = matches[0]
        ends = [i for i in range(start + 1, len(lines)) if re.match(r"^}", lines[i])]
        if not ends:
            raise RuntimeError("function end not found for %s()" % func_name)
        end = ends[0]

    default_idx = None
    for i in range(start, end):
        if re.match(r"^\s*\*\)\s*$", lines[i]):
            default_idx = i
            break
    if default_idx is None:
        # fallback: case block without a default branch -> insert before final esac
        for i in range(end - 1, start, -1):
            if re.match(r"^\s*esac\s*$", lines[i]):
                default_idx = i
                break
    if default_idx is None:
        raise RuntimeError("neither '*)' default nor 'esac' found in %s (%s)" % (path, func_name or "file"))

    backup(path)
    lines.insert(default_idx, snippet)
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print("  patched:", path)


def append_if_missing(path, snippet, marker):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if marker in text:
        print("  skip (already present):", path)
        return
    backup(path)
    with open(path, "a", encoding="utf-8") as f:
        if not text.endswith("\n"):
            f.write("\n")
        f.write("\n" + snippet)
    print("  appended:", path)


def copy_file(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.exists(dst):
        with open(dst, "rb") as a, open(src, "rb") as b:
            if a.read() == b.read():
                print("  same, skip:", dst)
                return
        backup(dst)
    shutil.copy2(src, dst)
    print("  copied:", dst)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    root = os.path.abspath(sys.argv[1])
    if not os.path.isdir(os.path.join(root, "target", "linux", "ramips")):
        print("ERROR: not an OpenWrt source tree:", root)
        sys.exit(1)

    print("Installing IK-C90 adaptation into", root)

    # 1. DTS / DTSI
    dts_dir = os.path.join(root, "target", "linux", "ramips", "dts")
    for name in ("mt7621_ikuai_ik-c90.dtsi", "mt7621_ikuai_ik-c90.dts"):
        copy_file(os.path.join(PKG, "target", "linux", "ramips", "dts", name),
                  os.path.join(dts_dir, name))

    # 2. mt7621.mk
    with open(os.path.join(PKG, "target", "linux", "ramips", "image", "mt7621.mk.ik-c90"),
              encoding="utf-8") as f:
        mk = f.read()
    append_if_missing(os.path.join(root, "target", "linux", "ramips", "image", "mt7621.mk"),
                      mk, "Device/ikuai_ik-c90")

    # 3. board.d/02_network
    net = os.path.join(root, "target", "linux", "ramips", "mt7621", "base-files",
                       "etc", "board.d", "02_network")
    insert_before_default(net,
                          '\tikuai,ik-c90)\n\t\tucidef_set_interfaces_lan_wan "lan1 lan2" "wan"\n\t\t;;\n',
                          'ucidef_set_interfaces_lan_wan "lan1 lan2" "wan"',
                          func_name="ramips_setup_interfaces")
    insert_before_default(net,
                          '\tikuai,ik-c90)\n\t\tlabel_mac=$(mtd_get_mac_binary factory 0x4)\n\t\t;;\n',
                          'label_mac=$(mtd_get_mac_binary factory 0x4)',
                          func_name="ramips_setup_macs")

    # 4. sysupgrade
    platform = os.path.join(root, "target", "linux", "ramips", "mt7621", "base-files",
                            "lib", "upgrade", "platform.sh")
    insert_before_default(platform,
                          '\tikuai,ik-c90)\n\t\tnand_do_upgrade "$1"\n\t\t;;\n',
                          'nand_do_upgrade "$1"',
                          func_name="platform_do_upgrade")

    # 5. uboot-envtools
    envtools = os.path.join(root, "package", "boot", "uboot-tools", "uboot-envtools",
                            "files", "ramips")
    insert_before_default(envtools,
                          '\tikuai,ik-c90)\n\t\tubootenv_add_uci_config "/dev/mtd1" "0x0" "0x20000" "0x20000"\n\t\t;;\n',
                          'ubootenv_add_uci_config "/dev/mtd1" "0x0" "0x20000" "0x20000"')

    # 6. rootfs overlay (files/ is picked up automatically by the OpenWrt build system)
    src_files = os.path.join(PKG, "files")
    dst_files = os.path.join(root, "files")
    for dirpath, _, filenames in os.walk(src_files):
        rel = os.path.relpath(dirpath, src_files)
        for fn in filenames:
            src = os.path.join(dirpath, fn)
            dst = os.path.join(dst_files, rel, fn)
            copy_file(src, dst)
            if fn in ("quectel-rm500u", "30-quectel-rm500u"):
                os.chmod(dst, 0o755)

    # 7. .config
    copy_file(os.path.join(PKG, "config", "openwrt-ik-c90.config"),
              os.path.join(root, ".config"))

    print("\nDone. Next steps:")
    print("  cd %s && make defconfig && make -j$(nproc)" % root)
    print("  Firmware: bin/targets/ramips/mt7621/openwrt-*-ramips-mt7621-ikuai_ik-c90-squashfs-sysupgrade.bin")


if __name__ == "__main__":
    main()
