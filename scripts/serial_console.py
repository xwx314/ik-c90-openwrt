#!/usr/bin/env python3
"""Interactive serial console for iKuai IK-C90 (U-Boot / OpenWrt).

Usage:
    python scripts/serial_console.py --port COM3 [--baud 115200] [--log console.log]

All traffic is written to the log file. Type lines and press Enter to send.
Commands starting with '/' are local:
    /quit        exit
    /send <s>    send raw string (no newline)
"""
import argparse
import datetime
import sys
import threading
import time

try:
    import serial  # pyserial
except ImportError:
    print("pyserial not installed. Run: python -m pip install pyserial")
    sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--log", default=None)
    args = ap.parse_args()

    logname = args.log or ("serial_%s.log" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
    ser = serial.Serial(args.port, args.baud, timeout=0.2)
    log = open(logname, "a", encoding="utf-8", errors="replace")
    print("== %s opened @ %d baud, logging to %s ==" % (args.port, args.baud, logname))
    print("== type lines + Enter to send; /quit to exit ==")

    stop = threading.Event()

    def reader():
        while not stop.is_set():
            data = ser.read(4096)
            if data:
                try:
                    text = data.decode("utf-8", errors="replace")
                except Exception:
                    text = repr(data)
                sys.stdout.write(text)
                sys.stdout.flush()
                log.write(text)
                log.flush()

    t = threading.Thread(target=reader, daemon=True)
    t.start()

    try:
        while True:
            line = input()
            if line.strip() == "/quit":
                break
            if line.startswith("/send "):
                ser.write(line[6:].encode())
                continue
            ser.write((line + "\n").encode())
            log.write("\n[SENT] %s\n" % line)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        stop.set()
        ser.close()
        log.close()
        print("\n== closed ==")


if __name__ == "__main__":
    main()
