#!/usr/bin/env python3
"""Provision bladeRF boards as plug-and-play gNB radios for netLabs!UG-5G sites.

Target state: FX3 firmware 2.6.0, FPGA 0.16.0 autoloaded from SPI flash at
power-up, the board's DC-offset calibration tables installed, the board recorded in ran/bladerf/boards.json.

  provision.py status                                   every connected board and what it still needs
  provision.py provision [--serial S] [--calibrate] [--role gnb|ue] [--tables-dir DIR]
      brings each connected board (or S) to the target: firmware first, reset through libbladeRF (no replug),
      then the FPGA autoload image, reset, verify. DC tables come from ran/bladerf/dc-tables/<serial>_dc_*.tbl,
      or are measured with --calibrate (TX port terminated or no antenna: the TX DC sweep drives the transmit chain).
Images are checked against pinned SHA-256 before anything is written. A board another process has open (a running
gNB or UE) is never touched. Exit status 0 when every board handled is at the target.
"""
import argparse, ctypes, datetime, hashlib, json, os, pathlib, platform, re, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
IMAGES = HERE / "images"
REGISTRY = HERE / "boards.json"
FW_WANT, FPGA_WANT = "2.6.0", "0.16.0"
PINNED = {  # file -> sha256 (published vendor firmware and FPGA images)
    "bladeRF_fw_v2.6.0.img": "a5f65bffd51107c09e36b45eda77593d900d975388bcfd83a9b6c3c45240b54a",
    "hostedx40-v0.16.0.rbf": "b21a50c87bccf915b8b1630354dbd07c87c17892c6011ec086bbf9e50dedc15a",
}
FPGA_IMAGE = {40: "hostedx40-v0.16.0.rbf"}   # x115 boards: add hostedx115-v0.16.0.rbf (nuand.com/fpga/v0.16.0) and its hash
DC_RANGES = ("1900M 2200M 1M",)              # both directions over all of band n1, so the board serves as gNB or UE


def say(m): print(f"\033[1;32m[bladerf]\033[0m {m}", flush=True)
def warn(m): print(f"\033[1;33m[bladerf]\033[0m {m}", flush=True)


def cli_path():
    for c in (shutil.which("bladeRF-cli"), "/opt/netlabs5g/oai/bladerf/bladeRF-cli", "/usr/local/bin/bladeRF-cli"):
        if c and os.access(c, os.X_OK):
            return c
    sys.exit("bladeRF-cli not found (sudo netlabs5g-site prepare installs it)")


CLI = None


def cli(*args, timeout=120):
    r = subprocess.run([CLI, *args], capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def serials():
    _, out = cli("-p", timeout=30)
    return re.findall(r"Serial:\s+([0-9a-f]{32})", out)


def info(s):
    rc, out = cli("-d", f"*:serial={s}", "-e", "version", "-e", "info", timeout=60)
    g = lambda rx: (re.search(rx, out) or [None, None])[1]
    busy = rc != 0 and re.search(r"busy|claim|in use|Failed to open|No devices available", out, re.I) is not None
    return {"serial": s, "busy": busy, "board": g(r"Board:\s+.*\((\w+)\)"), "fw": g(r"Firmware version:\s+(\S+)"),
            "fpga": g(r"FPGA version:\s+(\d+\.\d+\.\d+)"), "fpga_kle": int(g(r"FPGA size:\s+(\d+)") or 0),
            "usb": g(r"USB speed:\s+(\S+)"), "raw_rc": rc}


def fw_ok(v):  # the firmware reports e.g. "2.6.0-git-09c82087"
    return bool(v) and v.split("-")[0] == FW_WANT


def tables_installed(s, dirs):
    return all(any((pathlib.Path(d) / f"{s}_dc_{k}.tbl").exists() for d in dirs) for k in ("rx", "tx"))


def check_images(kle):
    need = ["bladeRF_fw_v2.6.0.img", FPGA_IMAGE.get(kle)]
    for f in need:
        if not f:
            sys.exit(f"no FPGA image for a {kle} kLE board in {IMAGES}; add it and its SHA-256 to PINNED")
        p = IMAGES / f
        if not p.exists():
            sys.exit(f"missing image {p}; run ran/bladerf/images/fetch-images.sh")
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if h != PINNED[f]:
            sys.exit(f"{f}: SHA-256 {h} does not match the pinned {PINNED[f]}; refusing to flash")


def lib_path():
    out = subprocess.run(["ldd", CLI], capture_output=True, text=True).stdout
    m = re.search(r"(\S*libbladeRF\.so[.\d]*)\s+=>\s+(\S+)", out)
    return m.group(2) if m else "libbladeRF.so.2"


def reset(s):
    """Reboot the FX3 from flash through libbladeRF (bladerf_device_reset), so new firmware and the FPGA autoload
    image take effect without unplugging. The handle is invalid afterwards; the process does not reuse it."""
    lib = ctypes.CDLL(lib_path())
    dev = ctypes.c_void_p()
    rc = lib.bladerf_open(ctypes.byref(dev), f"*:serial={s}".encode())
    if rc != 0:
        return False
    rc = lib.bladerf_device_reset(dev)
    return rc == 0


def usb_nodes():
    """(device node, readable serial or None) for every Nuand bladeRF 1 on USB, from sysfs."""
    out = []
    for d in pathlib.Path("/sys/bus/usb/devices").glob("*"):
        try:
            vid, pid = (d / "idVendor").read_text().strip(), (d / "idProduct").read_text().strip()
        except OSError:
            continue
        if (vid, pid) not in (("2cf0", "5246"), ("1d50", "6066")):
            continue
        bus, dev = int((d / "busnum").read_text()), int((d / "devnum").read_text())
        try:
            ser = (d / "serial").read_text().strip()
        except OSError:
            ser = None
        out.append((f"/dev/bus/usb/{bus:03d}/{dev:03d}", ser))
    return out


def usb_port_reset(s):
    """USBDEVFS_RESET on the board being provisioned, or on a bladeRF whose serial cannot be read (hung after a reset).
    Needs only write access to the device node (plugdev). A board another process has open is never reset: its
    serial is readable and differs from s."""
    import fcntl
    done = False
    for node, ser in usb_nodes():
        if ser not in (None, s):
            continue
        try:
            fd = os.open(node, os.O_WRONLY)
            try:
                fcntl.ioctl(fd, 0x5514, 0)  # USBDEVFS_RESET
                done = True
            finally:
                os.close(fd)
        except OSError:
            pass
    return done


def openable(s):
    """The board opens and answers (only 'version': 'info' fails while no FPGA is loaded, e.g. right after a
    firmware flash)."""
    rc, out = cli("-d", f"*:serial={s}", "-e", "version", timeout=30)
    return "Firmware version" in out


def wait_back(s, t=40):
    """Wait for the board to re-enumerate and open; if it hangs (seen after the FPGA autoload write: it enumerates
    but returns LIBUSB_ERROR_IO), reset its USB port once and wait again."""
    for attempt in (1, 2):
        t0 = time.time()
        time.sleep(4)
        while time.time() - t0 < t:
            if s in serials() and openable(s):
                time.sleep(2)  # FPGA autoload completes about a second after enumeration
                return True
            time.sleep(2)
        if attempt == 1:
            warn(f"{s}: not answering after the reset, resetting its USB port")
            if not usb_port_reset(s):
                return False
    return False


def calibrate(s, dest_dirs):
    say(f"{s}: measuring DC-offset tables (LMS calibration, then RX and TX sweeps 1900-2200 MHz; a few minutes)")
    tmp = tempfile.mkdtemp(prefix="bladerf-cal-")
    cmds = ["cal lms"] + [f"cal table dc {d} {DC_RANGES[0]}" for d in ("rx", "tx")]
    args = ["-d", f"*:serial={s}"]
    for c in cmds:
        args += ["-e", c]
    r = subprocess.run([CLI, *args], capture_output=True, text=True, cwd=tmp, timeout=1800)
    made = sorted(pathlib.Path(tmp).glob(f"{s}_dc_*.tbl"))
    if len(made) != 2:
        warn(f"{s}: calibration did not produce both tables:\n{r.stdout[-800:]}{r.stderr[-800:]}")
        return False
    for d in dest_dirs:
        pathlib.Path(d).mkdir(parents=True, exist_ok=True)
        for f in made:
            shutil.copy2(f, pathlib.Path(d) / f.name)
    return True


def record(i, role, tables):
    reg = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else {}
    prev = reg.get(i["serial"], {})
    reg[i["serial"]] = {"model": f"bladeRF {i['board'] or 'bladerf1'} x{i['fpga_kle']}", "firmware": i["fw"], "fpga": i["fpga"],
                        "fpga_autoload": True, "dc_tables": tables, "role": role or prev.get("role", "gnb"),
                        "usb": i["usb"], "provisioned_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                        "host": platform.node(), "notes": prev.get("notes", "")}
    REGISTRY.write_text(json.dumps(reg, indent=1, sort_keys=True) + "\n")


def status(args):
    found = serials()
    if not found:
        warn("no bladeRF on USB (use a USB 3 port; a powered hub for long transmit runs)")
        return 1
    dirs = [args.tables_dir, "/etc/Nuand/bladeRF", str(pathlib.Path.home() / ".config/Nuand/bladeRF")]
    reg = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else {}
    ok = True
    for s in found:
        i = info(s)
        if i["busy"]:
            say(f"{s}: in use by another process (running gNB/UE) - not probed"); continue
        todo = []
        if i["board"] and i["board"] != "bladerf1": todo.append(f"unsupported board {i['board']} (this kit drives bladeRF 1)")
        if not fw_ok(i["fw"]): todo.append(f"firmware {i['fw']} -> {FW_WANT}")
        if i["fpga"] != FPGA_WANT: todo.append(f"FPGA {i['fpga'] or 'not loaded'} -> {FPGA_WANT} autoload")
        if not tables_installed(s, dirs): todo.append("DC tables")
        if i["usb"] and i["usb"] != "SuperSpeed": todo.append(f"USB {i['usb']}: use a USB 3 port")
        ok &= not todo
        tag = f" [{reg[s]['role']}]" if s in reg else " [not in boards.json]"
        say(f"{s} x{i['fpga_kle']}{tag}: firmware {i['fw']}, FPGA {i['fpga'] or 'not loaded'}, USB {i['usb']} - "
            + ("ready" if not todo else "needs: " + "; ".join(todo)))
    return 0 if ok else 2


def provision(args):
    found = serials()
    targets = [args.serial] if args.serial else found
    if args.serial and args.serial not in found:
        sys.exit(f"{args.serial} is not on USB (found: {' '.join(found) or 'none'})")
    if not targets:
        warn("no bladeRF on USB"); return 1
    dirs = [d for d in (args.tables_dir, "/etc/Nuand/bladeRF") if d]
    install_dirs = ["/etc/Nuand/bladeRF"] if os.geteuid() == 0 else [str(pathlib.Path.home() / ".config/Nuand/bladeRF")]
    rc_all = 0
    for s in targets:
        i = info(s)
        if i["busy"]:
            warn(f"{s}: in use by another process (running gNB/UE) - skipped, stop it first (5g-down)"); rc_all = 3; continue
        if i["board"] != "bladerf1":
            warn(f"{s}: board {i['board']} is not a bladeRF 1; this kit's OAI build drives bladeRF 1 (x40/x115) only"); rc_all = 3; continue
        check_images(i["fpga_kle"])
        if not fw_ok(i["fw"]):
            say(f"{s}: flashing firmware {i['fw']} -> {FW_WANT}")
            rc, out = cli("-d", f"*:serial={s}", "-f", str(IMAGES / "bladeRF_fw_v2.6.0.img"), timeout=300)
            if rc != 0:
                warn(f"{s}: firmware flash failed:\n{out[-600:]}"); rc_all = 4; continue
            if not (reset(s) and wait_back(s)):
                warn(f"{s}: did not come back after the reset: unplug and replug it, then run provision again"); rc_all = 4; continue
            i = info(s)
        if i["fpga"] != FPGA_WANT:
            img = IMAGES / FPGA_IMAGE[i["fpga_kle"]]
            say(f"{s}: writing FPGA {FPGA_WANT} ({img.name}) to flash for autoload")
            rc, out = cli("-d", f"*:serial={s}", "-L", str(img), timeout=600)
            if rc != 0:
                warn(f"{s}: FPGA autoload write failed:\n{out[-600:]}"); rc_all = 4; continue
            if not (reset(s) and wait_back(s)):
                warn(f"{s}: did not come back after the reset: unplug and replug it, then run provision again"); rc_all = 4; continue
            i = info(s)
        if not fw_ok(i["fw"]) or i["fpga"] != FPGA_WANT:
            warn(f"{s}: after provisioning firmware {i['fw']}, FPGA {i['fpga']} (want {FW_WANT}/{FPGA_WANT})"); rc_all = 4; continue
        say(f"{s}: firmware {i['fw']}, FPGA {i['fpga']} autoloaded at power-up")
        repo_tables = sorted((HERE / "dc-tables").glob(f"{s}_dc_*.tbl"))
        tables = tables_installed(s, dirs + install_dirs)
        if not tables and len(repo_tables) == 2:
            for d in install_dirs:
                pathlib.Path(d).mkdir(parents=True, exist_ok=True)
                for f in repo_tables:
                    shutil.copy2(f, pathlib.Path(d) / f.name)
            tables = True; say(f"{s}: DC tables installed from the repository")
        if not tables and args.calibrate:
            tables = calibrate(s, install_dirs + [str(HERE / "dc-tables")])
            if tables: say(f"{s}: DC tables measured and stored (also in ran/bladerf/dc-tables for future sites)")
        if not tables:
            warn(f"{s}: no DC tables yet. With the TX port terminated (50 ohm) or no antenna: "
                 f"sudo netlabs5g-site bladerf --calibrate   (or provision.py provision --serial {s} --calibrate)")
        record(i, args.role, tables)
        say(f"{s}: recorded in {REGISTRY.relative_to(HERE.parents[1])}" + ("" if tables else " (DC tables pending)"))
    return rc_all


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["status", "provision"])
    ap.add_argument("--serial")
    ap.add_argument("--calibrate", action="store_true")
    ap.add_argument("--role", choices=["gnb", "ue"])
    ap.add_argument("--tables-dir", default="/etc/Nuand/bladeRF")
    a = ap.parse_args()
    CLI = cli_path()
    sys.exit(status(a) if a.cmd == "status" else provision(a))
