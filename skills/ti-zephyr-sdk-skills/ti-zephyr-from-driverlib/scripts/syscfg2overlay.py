#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-3-Clause
"""Turn the peripheral and pin choices of a SysConfig (.syscfg) project into a Zephyr overlay.

  syscfg2overlay.py -d <build-dir> <project.syscfg> [-o app.overlay]

For MSPM0 and MSPM33 driverlib projects (`/ti/driverlib/...` modules). Reads which UART, I2C and
SPI instances the project uses, on which pins, and the GPIO pins with their direction and pull,
then finds the matching Zephyr node and pin groups in a build of the same board (`-d`, any app,
e.g. the hello sample; its zephyr/zephyr.dts and zephyr.dts.pre are read). Prints an overlay:
  - &<node> { status = "okay"; pinctrl-0 = <&group ...>; pinctrl-names = "default"; } per instance;
  - a commented list of GPIO pins to turn into gpio-leds/gpio-keys or `gpios =` properties;
  - one line per SysConfig module with no automatic mapping (TIMER, ADC, DMA, ...), with the
    Zephyr subsystem to use.
Nothing is guessed: a pin with no matching group is reported, not invented. Read-only.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zephyr_build  # noqa: E402  (vendored next to this script)

ZEPHYR_API = {
    "UART": "UART: zephyr/drivers/uart.h (uart_poll_out, uart_irq_*, async uart_tx/rx)",
    "I2C": "I2C: zephyr/drivers/i2c.h (i2c_write_read_dt, i2c_burst_read)",
    "SPI": "SPI: zephyr/drivers/spi.h (spi_transceive_dt)",
    "GPIO": "GPIO: zephyr/drivers/gpio.h (gpio_pin_configure_dt, gpio_pin_set_dt, callbacks)",
    "TIMER": "timers: k_timer for software timing; zephyr/drivers/counter.h for a hardware timer",
    "PWM": "PWM: zephyr/drivers/pwm.h (pwm_set_dt), node pwm-leds or pwms = <...>",
    "CAPTURE": "input capture: zephyr/drivers/pwm.h pwm_capture_* or counter",
    "ADC": "ADC: zephyr/drivers/adc.h (adc_read_dt), io-channels",
    "HSADC": "ADC: zephyr/drivers/adc.h (adc_read_dt), io-channels",
    "DAC12": "DAC: zephyr/drivers/dac.h",
    "DMA_DYNAMIC": "DMA: zephyr/drivers/dma.h; most drivers use DMA themselves when configured",
    "DMA": "DMA: zephyr/drivers/dma.h; most drivers use DMA themselves when configured",
    "MCAN": "CAN: zephyr/drivers/can.h (chosen zephyr,canbus)",
    "WWDT": "watchdog: zephyr/drivers/watchdog.h (aliases watchdog0)",
    "RTCA": "RTC: zephyr/drivers/rtc.h",
    "RTC": "RTC: zephyr/drivers/rtc.h",
    "TRNG": "entropy: zephyr/drivers/entropy.h, sys_rand_get()",
    "CRCP": "CRC: zephyr/drivers/crc.h or sys/crc.h (software)",
    "CRC": "CRC: zephyr/drivers/crc.h or sys/crc.h (software)",
    "AESADV": "crypto: zephyr/crypto/crypto.h, or PSA crypto",
    "AES": "crypto: zephyr/crypto/crypto.h, or PSA crypto",
    "COMP": "comparator: zephyr/drivers/comparator.h where supported",
    "VREF": "VREF: set in the devicetree vref node used by the ADC",
    "SYSCTL": "clocks and power: board devicetree clock nodes (&hfxt, &syspll, ...) and CONFIG_PM",
    "Board": "debug pins: handled by the board, nothing to do",
    "NONMAIN": "NONMAIN flash config: not set from Zephyr; keep the factory/SysConfig setting",
}
SKIP = {"Board"}


def parse_syscfg(text):
    """{var: {'module': X, 'props': {path: value}}} for each module instance."""
    insts, mods = {}, {}
    for var, mod in re.findall(r'const\s+(\w+)\s*=\s*scripting\.addModule\("/ti/driverlib/(\w+)"', text):
        mods[var] = mod
        insts[var] = {"module": mod, "props": {}}
    for var, parent in re.findall(r"const\s+(\w+)\s*=\s*(\w+)\.addInstance\(\)", text):
        if parent in mods:
            insts[var] = {"module": mods[parent], "props": {}}
    for var, path, val in re.findall(r'^\s*(\w+)\.([\w.$\[\]]+)\s*=\s*"?([^";\n]*)"?\s*;?\s*$', text, re.M):
        if var in insts:
            insts[var]["props"][path] = val.strip()
    # drop module objects that only hold instances
    return {v: d for v, d in insts.items() if d["props"] or not any(p == v for p in mods)}


def load(bdir):
    if not zephyr_build.cmake_cache(bdir):
        sys.exit("syscfg2overlay: %s is not a build directory" % bdir)
    edt = zephyr_build.load_edt("", bdir)
    pre = open(os.path.join(bdir, "zephyr", "zephyr.dts.pre"), encoding="utf-8").read()
    groups = sorted(set(re.findall(r"\b([a-z][a-z0-9_]*_p[a-z]\d+):\s*\1\s*\{", pre)))
    return edt, groups


def zephyr_node(edt, kind, assign):
    """SysConfig peripheral name -> Zephyr node. UART0/I2C1/SPI1 (MSPM0) -> uart0/i2c1/spi1;
    UC1_0 / UC12 (MSPM33 unicomm) -> unicomm1_0_<kind> / unicomm12_<kind>."""
    want = []
    m = re.match(r"UC(\d+)(?:_(\d+))?$", assign)
    if m:
        uc = "unicomm%s%s" % (m.group(1), "_" + m.group(2) if m.group(2) else "")
        want = ["%s_%s" % (uc, kind.lower())]
        prefix = "uc%s" % m.group(1)
    else:
        want = [assign.lower()]
        prefix = assign.lower()
    labels = {l: n for n in edt.nodes for l in n.labels}
    for w in want:
        if w in labels:
            return w, labels[w], prefix
    return None, None, prefix


def pin_group(groups, prefix, func, pin):
    """The group for <prefix>_..<func>.._<pin>, e.g. uart0_tx_pa10 or uc12_tx_sda_pico_pa10."""
    pin = pin.lower()
    cands = [g for g in groups if g.startswith(prefix + "_") and g.endswith("_" + pin)
             and func in g[len(prefix) + 1:-len(pin) - 1].split("_")]
    return cands[0] if len(cands) == 1 else (sorted(cands, key=len)[0] if cands else None)


PINS = {  # SysConfig pin property -> function word(s) in the Zephyr group name
    "UART": [("txPin", "tx"), ("rxPin", "rx"), ("ctsPin", "cts"), ("rtsPin", "rts")],
    "I2C": [("sdaPin", "sda"), ("sclPin", "scl")],
    "SPI": [("sclkPin", "sclk"), ("mosiPin", "pico"), ("misoPin", "poci"), ("picoPin", "pico"),
            ("pociPin", "poci"), ("cs0Pin", "cs0"), ("cs1Pin", "cs1"), ("cs2Pin", "cs2"),
            ("cs3Pin", "cs3")],
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-d", "--build-dir", required=True)
    ap.add_argument("syscfg")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    text = open(a.syscfg, encoding="utf-8", errors="replace").read()
    insts = parse_syscfg(text)
    edt, groups = load(a.build_dir)
    out, notes, unmapped = [], [], {}
    dev = re.search(r'--device "([^"]+)"', text)
    out.append("/* From %s%s by syscfg2overlay.py. Review before use. */"
               % (os.path.basename(a.syscfg), " (device %s)" % dev.group(1) if dev else ""))
    for var, d in insts.items():
        mod, p = d["module"], d["props"]
        name = p.get("$name", var)
        if mod in PINS:
            assign = p.get("peripheral.$assign", "")
            if not assign:
                notes.append("%s (%s): no peripheral.$assign; SysConfig picks one at generation, "
                             "assign it in SysConfig first" % (name, mod))
                continue
            label, node, prefix = zephyr_node(edt, mod, assign)
            if not node:
                notes.append("%s: %s %s has no Zephyr node in this build" % (name, mod, assign))
                continue
            refs, missing = [], []
            for prop, func in PINS[mod]:
                pin = p.get("peripheral.%s.$assign" % prop)
                if not pin:
                    continue
                g = pin_group(groups, prefix, func, pin)
                (refs if g else missing).append(g or "%s on %s" % (func, pin))
            out.append("")
            out.append("/* SysConfig %s: %s %s */" % (name, mod, assign))
            # a unicomm function node only works with its unicomm parent enabled (as the board does
            # for its console)
            parent = node.parent
            if parent is not None and parent.compats and parent.compats[0] == "ti,unicomm" \
                    and parent.labels and parent.status != "okay":
                out.append("&%s {" % parent.labels[0])
                out.append('\tstatus = "okay";')
                out.append("};")
                out.append("")
            out.append("&%s {" % label)
            out.append('\tstatus = "okay";')
            if refs:
                out.append("\tpinctrl-0 = <%s>;" % " ".join("&" + r for r in refs))
                out.append('\tpinctrl-names = "default";')
            if mod == "UART":
                # SysConfig leaves defaults out of the file: UART 9600 baud
                out.append("\tcurrent-speed = <%s>;%s" % (p.get("targetBaudRate", "9600"),
                           "" if "targetBaudRate" in p else "  /* SysConfig default */"))
            elif mod == "I2C":
                hz = p.get("basicControllerBusSpeed")
                std = p.get("basicControllerStandardBusSpeed", "Standard")
                hz = hz or {"Standard": "100000", "Fast": "400000", "FastPlus": "1000000"}.get(std, "100000")
                out.append("\tclock-frequency = <%s>;%s" % (hz, "" if "basicControllerBusSpeed" in p
                           else "  /* SysConfig %s */" % std))
            elif mod == "SPI" and "targetBitRate" in p:
                notes.append("%s: SPI %s Hz: in Zephyr the speed is per device, set "
                             "spi-max-frequency = <%s> on the child node or in struct spi_config"
                             % (name, p["targetBitRate"], p["targetBitRate"]))
            out.append("};")
            for m in missing:
                notes.append("%s: no pin group for %s; check the pin in the datasheet pin mux table"
                             % (name, m))
        elif mod == "GPIO":
            for k, v in p.items():
                m = re.match(r"associatedPins\[(\d+)\]\.pin\.\$assign$", k)
                if not m:
                    continue
                i = m.group(1)
                pname = p.get("associatedPins[%s].$name" % i, "pin%s" % i)
                dirn = p.get("associatedPins[%s].direction" % i, "OUTPUT")
                pull = p.get("associatedPins[%s].internalResistor" % i, "")
                port, num = v[1].lower(), int(v[2:])
                flags = "GPIO_ACTIVE_HIGH"
                if pull == "PULL_UP":
                    flags = "(GPIO_ACTIVE_LOW | GPIO_PULL_UP)"
                elif pull == "PULL_DOWN":
                    flags += " | GPIO_PULL_DOWN"
                kind = "gpio-keys (input)" if dirn == "INPUT" else "gpio-leds or a gpios property (output)"
                ctl = "gpio%s" % port
                if ctl not in {l for n in edt.nodes for l in n.labels}:
                    ctl += " (no such GPIO node in this build)"
                notes.append("GPIO %s.%s on %s: %s, gpios = <&%s %d %s>"
                             % (name, pname, v, kind, ctl, num, flags))
        elif mod not in SKIP:
            unmapped.setdefault(mod, []).append(name)
    # the drivers are only compiled with their subsystem on
    kcfg = {"UART": "CONFIG_SERIAL=y", "I2C": "CONFIG_I2C=y", "SPI": "CONFIG_SPI=y", "GPIO": "CONFIG_GPIO=y"}
    used = sorted({kcfg[d["module"]] for d in insts.values() if d["module"] in kcfg})
    if used:
        notes.insert(0, "prj.conf: " + "  ".join(used))
    text_out = "\n".join(out) + "\n"
    if a.output:
        with open(a.output, "w", encoding="utf-8") as f:
            f.write(text_out)
        print("syscfg2overlay: wrote %s" % a.output)
    else:
        sys.stdout.write(text_out)
    if notes:
        print("\n/* To do by hand:", file=sys.stderr if a.output is None else sys.stdout)
        for n in notes:
            print(" * " + n, file=sys.stderr if a.output is None else sys.stdout)
        print(" */", file=sys.stderr if a.output is None else sys.stdout)
    if unmapped:
        stream = sys.stderr if a.output is None else sys.stdout
        print("\n/* Not converted (no pin mux to map); use the Zephyr API instead:", file=stream)
        for mod, names in sorted(unmapped.items()):
            print(" * %s (%s): %s" % (mod, ", ".join(names), ZEPHYR_API.get(mod, "see docs.zephyrproject.org")), file=stream)
        print(" */", file=stream)
    return 0


if __name__ == "__main__":
    sys.exit(main())
