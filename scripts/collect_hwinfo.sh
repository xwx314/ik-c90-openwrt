#!/bin/sh
# Read-only hardware info collector for iKuai IK-C90.
# Run on the stock iKuai firmware (if shell access is available) or on a
# temporary OpenWrt initramfs image. Does NOT modify the device.
# Output: /tmp/ik-c90-hwinfo.txt and /tmp/ik-c90-factory.bin
# Retrieve with: scp root@<device-ip>:/tmp/ik-c90-hwinfo.txt .

OUT=/tmp/ik-c90-hwinfo.txt
: > "$OUT"

say() { printf '\n===== %s =====\n' "$1" >> "$OUT"; }
run() { printf '$ %s\n' "$1" >> "$OUT"; eval "$1" >> "$OUT" 2>&1; }

say "BASIC"
run "date"
run "uname -a"
run "cat /proc/cpuinfo"
run "cat /proc/meminfo | head -n 5"
run "dmesg | grep -iE 'mt7621|nand|mtd|pcie|pci|mt7915|mt76|usb|2c7c|cdc_ncm|partition|bootloader|uboot' | head -n 200"

say "MTD / FLASH"
run "cat /proc/mtd"
run "cat /proc/partitions"
run "ls -l /dev/mtd*"
run "fw_printenv 2>&1 | head -n 80"
run "dd if=/dev/mtd0 bs=64k count=8 2>/dev/null | tr -c '[:print:]\n' '\n' | grep -iE 'bootcmd|bootargs|nmbm|nand read|loadaddr' | head -n 40"
run "dmesg 2>/dev/null | grep -iE 'spi-nand|spi_nand|mt7621-nand|nand_controller|W25N|GD5F|MX35|MX25' | head -n 40"

say "PCIe (WiFi)"
run "lspci 2>&1"
run "for d in /sys/bus/pci/devices/*; do echo \"\$d: \$(cat \$d/vendor 2>/dev/null) \$(cat \$d/device 2>/dev/null)\"; done"
run "ls -l /sys/bus/pci/devices/"

say "USB (5G modem)"
run "lsusb 2>&1"
run "for d in /sys/bus/usb/devices/*; do [ -f \"\$d/idVendor\" ] && echo \"\$(basename \$d): \$(cat \$d/idVendor):\$(cat \$d/idProduct) \$(cat \$d/product 2>/dev/null)\"; done"
run "ls -l /dev/ttyUSB* /dev/ttyACM* /dev/cdc-wdm* 2>&1"
run "ip -s link 2>&1 || ifconfig -a 2>&1"

say "GPIO / LED / BUTTON"
run "cat /sys/kernel/debug/gpio 2>&1"
run "for d in /sys/class/gpio/gpiochip*; do echo \"\$d: \$(cat \$d/label 2>/dev/null) base=\$(cat \$d/base 2>/dev/null) ngpio=\$(cat \$d/ngpio 2>/dev/null)\"; cat \$d/gpio-line-names 2>/dev/null; done"
run "ls -l /sys/class/leds/ 2>&1"
run "cat /sys/kernel/debug/pinctrl/*/pinmux-pins 2>&1 | head -n 150"

say "FACTORY DUMP (for EEPROM / MAC offset analysis)"
FACTORY_MTD=$(awk '/"factory"/ {gsub("mtd", "", $1); print $1; exit}' /proc/mtd)
if [ -n "$FACTORY_MTD" ] && [ -c "/dev/mtd$FACTORY_MTD" ]; then
	dd if="/dev/mtd$FACTORY_MTD" of=/tmp/ik-c90-factory.bin 2>>"$OUT"
	ls -l /tmp/ik-c90-factory.bin >> "$OUT"
	printf '\nFactory hexdump (first 256 bytes):\n' >> "$OUT"
	od -Ax -tx1 -N 256 /tmp/ik-c90-factory.bin >> "$OUT" 2>&1
else
	echo "factory MTD partition not found" >> "$OUT"
fi

say "MANUAL CHECKS (please report these too)"
cat >> "$OUT" <<'EOF'
1. Serial console: 3.3V TTL, 115200n8. Capture U-Boot banner + bootcmd + kernel dmesg.
2. Buttons: press and hold Reset, then cat /sys/kernel/debug/gpio -> which GPIO changes?
   Repeat for MESH button.
3. LEDs: note which GPIO toggles for PWR / Wi-Fi / 4G / 5G.
4. Teardown: exact WiFi chip silkscreen (MT7915D / MT7916 / MT7975?) and which PCIe slot.
5. Modem power/reset GPIO: if RM500U-CNV is held in reset by a GPIO, note the pin.
6. Flash chip silkscreen: parallel TSOP-48 NAND vs 8-pin SPI NAND (W25N01GV/GD5F1GQ4)?
   This decides whether the DTS uses &nand or &spi0.
EOF

echo "Done: $OUT"
echo "Please upload $OUT (and /tmp/ik-c90-factory.bin if present)."
