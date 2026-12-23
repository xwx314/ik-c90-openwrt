#!/usr/bin/env python3
"""Baud-rate scanner + U-Boot probe for iKuai IK-C90.

For each candidate baud rate:
  1. wait up to 120s for the user to power-cycle the router
  2. read the boot stream for ~15s
  3. score printable-character ratio; >60% + boot keywords = match
  4. on match: interrupt autoboot, run read-only command set, save log

READ-ONLY. Usage:
  python scripts/baud_scan.py --port COM3
"""
import datetime
import sys
import time

import serial

CANDIDATES = [115200, 57600, 38400, 19200, 9600, 230400, 460800, 921600, 576000, 1500000]

CMDS = ["version", "printenv", "nand info", "mtdparts"]

def score(buf):
    if not buf:
        return 0.0
    printable = sum(1 for b in buf if 32 <= b < 127 or b in (9, 10, 13))
    return printable / len(buf)

def main():
    port = sys.argv[sys.argv.index('--port') + 1] if '--port' in sys.argv else 'COM3'
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log = open("baudscan_%s.log" % ts, "w", encoding="utf-8", errors="replace")

    def say(msg):
        print(msg, flush=True)
        log.write(msg + "\n")
        log.flush()

    # passive capture with per-byte timestamps for bit-level analysis
    say("== passive capture @115200 with timestamps; power-cycle the router ==")
    try:
        ser = serial.Serial(port, 115200, timeout=0.05, rtscts=False, dsrdtr=False)
    except Exception as e:
        say("open failed: %s" % e)
        return
    buf = b""
    stamps = []
    t0 = time.time()
    quiet = 0.0
    while time.time() - t0 < 150:
        n = ser.in_waiting
        if n:
            data = ser.read(n)
            buf += data
            stamps.append((time.time(), len(data)))
            quiet = 0.0
        else:
            quiet += 0.05
        if buf and quiet > 6.0:
            break  # capture window ended (stream went silent)
    ser.close()
    say("captured %d bytes in %.1fs" % (len(buf), time.time() - t0))
    with open("rawcap_%s.bin" % ts, "wb") as f:
        f.write(buf)
    say("raw saved: rawcap_%s.bin" % ts)
    s = score(buf)
    kw = any(k in buf for k in (b"U-Boot", b"MT7621", b"boot"))
    say("printable=%.0f%% keyword=%s" % (s * 100, kw))
    if s > 0.6:
        say("== 115200 readable, done ==")
        log.close()
        return
    # otherwise continue full baud scan
    say("== 115200 unreadable, scanning candidates ==")
    for baud in CANDIDATES:
        say("\n== try %d baud: power-cycle the router now (wait data, up to 120s) ==" % baud)
        try:
            ser = serial.Serial(port, baud, timeout=0.2)
        except Exception as e:
            say("  open failed: %s" % e)
            continue
        buf = b""
        t0 = time.time()
        got_data = False
        while time.time() - t0 < 120:
            data = ser.read(4096)
            if data:
                buf += data
                got_data = True
                if len(buf) > 2000:
                    break
            if not got_data and time.time() - t0 > 120:
                break
        if not buf:
            say("  no data, next baud")
            ser.close()
            continue

        s = score(buf)
        kw = any(k in buf for k in (b"U-Boot", b"MT7621", b"uboot", b"Bootlog", b"bootloader"))
        say("  got %d bytes, printable=%.0f%%, keyword=%s" % (len(buf), s * 100, kw))
        log.write(repr(buf[:4000]) + "\n\n")
        log.flush()

        if s > 0.6 or (kw and s > 0.35):
            say("== MATCH: baud=%d ==" % baud)
            time.sleep(0.5)
            for _ in range(6):
                ser.write(b"\x03")
                ser.write(b"\n")
                time.sleep(0.4)
            ser.reset_input_buffer()
            time.sleep(1.5)
            out = b""
            for cmd in CMDS:
                say("== send: %s ==" % cmd)
                ser.write((cmd + "\n").encode())
                t1 = time.time()
                while time.time() - t1 < 4:
                    d = ser.read(4096)
                    if d:
                        out += d
                        log.write(d.decode("utf-8", errors="replace"))
                        log.flush()
                ser.reset_input_buffer()
            text = out.decode("utf-8", errors="replace")
            for line in text.splitlines():
                if any(k in line for k in ("baudrate", "bootcmd", "bootargs", "mtdparts", "nand", "MT7621", "DDR", "U-Boot")):
                    say("  | " + line.strip())
            say("== DONE. Full log: baudscan_%s.log ==" % ts)
            ser.close()
            return
        say("  mismatch, next candidate...")
        ser.close()

    say("== all candidates exhausted ==")
    log.close()

if __name__ == "__main__":
    main()
