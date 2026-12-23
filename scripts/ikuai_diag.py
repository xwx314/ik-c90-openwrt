#!/usr/bin/env python3
"""Login to the iKuai console over serial and run read-only diagnostics.

Usage: python scripts/ikuai_diag.py --port COM3 --user admin --pass PASSWORD
"""
import datetime
import sys
import time

import serial

DIAG_CMDS = [
    "cat /proc/mtd",
    "cat /proc/partitions",
    "cat /proc/cpuinfo | head -n 20",
    "ip addr",
    "ip link",
    "dmesg | grep -iE 'mt791|mt76 |14c3|pcie|pci |xhci|usb|2c7c|cdc|option|gpio|nand|nmbm|ubi'",
    "ls /sys/bus/pci/devices/",
    "for d in /sys/bus/pci/devices/*; do echo $d $(cat $d/vendor) $(cat $d/device) $(cat $d/class 2>/dev/null); done",
    "lsmod",
    "cat /sys/kernel/debug/gpio",
    "ls /sys/class/leds/ /sys/class/gpio/",
    "cat /proc/net/dev",
    "mount",
    "df -h",
    "cat /proc/gpio 2>/dev/null",
    "iwconfig 2>/dev/null; ifconfig -a 2>/dev/null | head -n 40",
]

def main():
    args = sys.argv
    port = args[args.index('--port') + 1] if '--port' in args else 'COM3'
    user = args[args.index('--user') + 1] if '--user' in args else 'admin'
    pw = args[args.index('--pass') + 1] if '--pass' in args else ''
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log = open("ikuai_diag_%s.log" % ts, "w", encoding="utf-8", errors="replace")

    def say(m):
        print(m, flush=True)
        log.write(m + "\n"); log.flush()

    def rd(sec, tail_repl=0.6):
        end = time.time() + sec
        out = b""
        while time.time() < end:
            d = ser.read(4096)
            if d:
                out += d
                log.write(d.decode("utf-8", errors="replace")); log.flush()
                end = max(end, time.time() + tail_repl)
        return out

    ser = serial.Serial(port, 115200, timeout=0.1)
    say("== open %s, press Enter to reveal login prompt ==" % port)
    ser.write(b"\r\n")
    out = rd(4)
    tries = 0
    while b"Login" not in out and b"login" not in out and tries < 3:
        out = rd(5)
        tries += 1
    if b"Login" not in out and b"login" not in out:
        say("!! no Login prompt found; is the router running the system?")
    say("== sending user: %s ==" % user)
    ser.write((user + "\r\n").encode())
    time.sleep(1.0)
    out = rd(3)
    say("== sending password ==")
    ser.write((pw + "\r\n").encode())
    time.sleep(2.0)
    out = rd(4)
    say("== post-login head ==")
    say(out.decode("utf-8", errors="replace")[-800:])

    for cmd in DIAG_CMDS:
        say("\n===== %s" % cmd)
        ser.write((cmd + "\r\n").encode())
        out = rd(6)
        text = out.decode("utf-8", errors="replace")
        say(text[:3000])

    # factory dump -> hexdump via serial (512B is quick)
    say("\n===== factory EEPROM analysis")
    ser.write("cat /proc/mtd | grep -i fact\r\n".encode())
    rd(3)
    ser.write("dd if=/dev/mtd3 of=/tmp/fac.bin 2>/dev/null; ls -l /tmp/fac.bin\r\n".encode())
    rd(4)
    ser.write("hexdump -C /tmp/fac.bin | head -n 80\r\n".encode())
    rd(8)
    ser.write("hexdump -C /tmp/fac.bin | tail -n 80\r\n".encode())
    rd(8)
    say("== done. log: ikuai_diag_%s.log ==" % ts)
    ser.close()
    log.close()

if __name__ == "__main__":
    main()
