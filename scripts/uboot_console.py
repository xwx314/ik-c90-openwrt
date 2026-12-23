#!/usr/bin/env python3
"""Enter the MTK U-Boot boot menu console (option 0) and dump read-only info.

Flow:
  1. watch serial at 115200
  2. on 'Hit any key to stop autoboot' -> press Enter to break into Boot Menu
  3. on 'U-Boot Boot Menu' -> send '0' to open U-Boot console
  4. run read-only commands: version, printenv, nand info, mtdparts, bdinfo
  5. save everything to a log

Usage: python scripts/uboot_console.py --port COM3
"""
import datetime
import sys
import time

import serial

CMDS = ["version", "printenv", "nand info", "mtdparts", "bdinfo", "nmbm"]

def main():
    port = sys.argv[sys.argv.index('--port') + 1] if '--port' in sys.argv else 'COM3'
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log = open("console_%s.log" % ts, "w", encoding="utf-8", errors="replace")

    def say(msg):
        print(msg, flush=True)
        log.write(msg + "\n")
        log.flush()

    say("== console capture on %s @115200; power-cycle the router whenever ready (script waits 10 min) ==" % port)
    ser = serial.Serial(port, 115200, timeout=0.05)
    buf = b""
    t0 = time.time()
    state = "wait_autoboot"

    def pump(duration):
        nonlocal buf
        end = time.time() + duration
        while time.time() < end:
            d = ser.read(4096)
            if d:
                buf += d
                log.write(d.decode("utf-8", errors="replace"))
                log.flush()
                return d
        return b""

    while time.time() - t0 < 600:
        d = pump(0.05)
        text_tail = buf[-200:]

        if state == "wait_autoboot" and b"Hit any key to stop autoboot" in buf:
            say("== autoboot prompt seen, pressing Enter to open Boot Menu ==")
            ser.write(b"\r")
            ser.write(b"\r")
            buf = b""
            state = "wait_menu"
            t0 = time.time()

        elif state == "wait_menu" and b"U-Boot Boot Menu" in buf:
            say("== Boot Menu detected, selecting 0 (U-Boot console) ==")
            time.sleep(0.3)
            ser.write(b"0")
            ser.write(b"\r")
            buf = b""
            state = "console"
            t0 = time.time()
            time.sleep(1.0)
            pump(1.5)
            buf = b""

        elif state == "console":
            # wait for a prompt-like tail then run commands
            if buf.endswith(b"# ") or buf.endswith(b"#") or b"#" in text_tail[-40:]:
                cmd = CMDS.pop(0) if CMDS else None
                if cmd is None:
                    say("== DONE. Log: console_%s.log ==" % ts)
                    break
                say("== send: %s ==" % cmd)
                ser.write((cmd + "\n").encode())
                buf = b""
                time.sleep(0.5)
                pump(3.0)
                buf = b""
            elif time.time() - t0 > 12 and CMDS:
                # no clean prompt detected; try sending anyway
                cmd = CMDS.pop(0)
                say("== send (no prompt match): %s ==" % cmd)
                ser.write((cmd + "\n").encode())
                buf = b""
                t0 = time.time()
                pump(3.0)
                buf = b""
        else:
            if time.time() - t0 > 590 and state in ("wait_autoboot", "wait_menu"):
                say("== timeout waiting for %s; power-cycle again ==" % state)
                break

    ser.close()
    log.close()

if __name__ == "__main__":
    main()
