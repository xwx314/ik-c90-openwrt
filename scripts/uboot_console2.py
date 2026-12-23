#!/usr/bin/env python3
"""Enter MTK U-Boot console (iKuai#) with high-rate '0' burst, then dump info.

State machine runs every loop iteration (not gated on received data):
  1. listen for U-Boot boot signature
  2. fire '0' every 10ms for 45s (bootdelay=0 -> millisecond window)
  3. on 'iKuai#' prompt: stop burst, flush line, run read-only commands
  4. save everything to a log

Usage: python scripts/uboot_console2.py --port COM3
"""
import datetime
import sys
import time

import serial

CMDS = ["help", "nand dump 0x100000 0x400", "nand dump 0x1000e0 0x60", "printenv"]

def main():
    port = sys.argv[sys.argv.index('--port') + 1] if '--port' in sys.argv else 'COM3'
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    log = open("console2_%s.log" % ts, "w", encoding="utf-8", errors="replace")

    def say(msg):
        print(msg, flush=True)
        log.write(msg + "\n"); log.flush()

    say("== listening on %s @115200; power-cycle the router whenever ready ==" % port)
    ser = serial.Serial(port, 115200, timeout=0.05)
    allbuf = b""
    t0 = time.time()
    fired = False
    burst_start = 0.0
    next_fire = 0.0
    in_console = False
    t_cmd = 0.0
    cmd_sent = False

    while time.time() - t0 < 600:
        # --- read & record ---
        d = ser.read(4096)
        if d:
            allbuf += d
            log.write(d.decode("utf-8", errors="replace"))
            log.flush()

        # --- stage 1: detect boot signature ---
        if not fired and (
            b"Hit any key to stop autoboot" in allbuf[-500:]
            or b"U-Boot 2018" in allbuf[-500:]
            or b"MT7621AT ver" in allbuf[-500:]
        ):
            say("== U-Boot signature seen; start 45s high-rate '0' burst ==")
            fired = True
            burst_start = time.time()
            next_fire = 0.0

        # --- stage 2: detect console prompt ---
        if fired and not in_console and b"iKuai#" in allbuf[-400:]:
            say("== console prompt (iKuai#) detected ==")
            in_console = True
            time.sleep(0.3)
            ser.reset_input_buffer()
            ser.write(b"\r")           # flush clogged command line
            t_cmd = time.time()
            time.sleep(1.0)
            ser.reset_input_buffer()

        # --- stage 3: run commands ---
        if in_console and CMDS and time.time() - t_cmd > 1.0:
            cmd = CMDS.pop(0)
            say("== send: %s ==" % cmd)
            ser.write((cmd + "\r").encode())
            t_cmd = time.time()
            # let the response flow for a bit
            tend = time.time() + 6
            while time.time() < tend:
                d2 = ser.read(4096)
                if d2:
                    allbuf += d2
                    log.write(d2.decode("utf-8", errors="replace"))
                    log.flush()
                    tend = max(tend, time.time() + 0.6)
            if CMDS:
                time.sleep(0.5)
        elif in_console and not CMDS:
            say("== DONE. Log: console2_%s.log ==" % ts)
            break

        # --- burst (stage 2 not yet reached) ---
        if fired and not in_console:
            now = time.time()
            if now - burst_start > 45:
                say("== 45s burst window over without console prompt; retry needed ==")
                break
            if now >= next_fire:
                ser.write(b"0")
                next_fire = now + 0.01

    ser.close()
    log.close()

if __name__ == "__main__":
    main()
