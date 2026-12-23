#!/usr/bin/env python3
"""Automatic U-Boot probe for iKuai IK-C90.

Watches the serial port while you power on the router. When the U-Boot
autoboot countdown / prompt is detected it presses Ctrl+C (or a key), then
runs a read-only command set and saves everything to a log:
    printenv / nand info / nand device / mtdparts / version / bdinfo

Usage:
    python scripts/uboot_probe.py --port COM3

NO WRITE COMMANDS ARE EVER SENT. Read-only probing only.
"""
import argparse
import datetime
import sys
import time

try:
    import serial
except ImportError:
    print("pyserial not installed. Run: python -m pip install pyserial")
    sys.exit(1)

PROMPTS = (b"IK-C90 #", b"iKuai #", b"u-boot>", b"U-Boot>", b"MT7621 #", b"IKAI #", b"ubi>")
COUNTDOWN = b"Hit any key to stop autoboot"

READONLY_CMDS = [
    "version",
    "bdinfo",
    "printenv",
    "nand info",
    "nand device",
    "nand bad",
    "mtdparts",
    "nmbm",
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--timeout", type=int, default=150,
                    help="seconds to wait for U-Boot before giving up")
    args = ap.parse_args()

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    logname = "uboot_%s.log" % ts
    ser = serial.Serial(args.port, args.baud, timeout=0.2)
    buf = b""
    log = open(logname, "w", encoding="utf-8", errors="replace")
    print("== waiting for U-Boot on %s; power on the router now ==" % args.port)
    print("== log: %s ==" % logname)

    state = "watch"
    t0 = time.time()
    while True:
        if time.time() - t0 > args.timeout:
            print("\n== timeout: no U-Boot detected in %ds. Check wiring (GND/TX/RX), power cycle and retry ==" % args.timeout)
            break
        data = ser.read(1024)
        if data:
            buf += data
            try:
                sys.stdout.write(data.decode("utf-8", errors="replace"))
            except Exception:
                pass
            log.write(data.decode("utf-8", errors="replace"))
            log.flush()

            if state == "watch":
                if COUNTDOWN in buf or any(p in buf for p in PROMPTS):
                    print("\n== U-Boot detected, interrupting autoboot ==")
                    for _ in range(5):
                        ser.write(b"\x03")
                        ser.write(b"\n")
                        time.sleep(0.4)
                    ser.reset_input_buffer()
                    state = "probe"
                    buf = b""
                    t0 = time.time()
            elif state == "probe":
                if time.time() - t0 > 3 and buf:
                    cmd = READONLY_CMDS.pop(0) if READONLY_CMDS else None
                    if cmd is None:
                        print("\n== done. Log saved to %s ==" % logname)
                        break
                    print("\n== sending: %s ==" % cmd)
                    ser.write((cmd + "\n").encode())
                    buf = b""
                    t0 = time.time()
        else:
            time.sleep(0.05)

    ser.close()
    log.close()


if __name__ == "__main__":
    main()
