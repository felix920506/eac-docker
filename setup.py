#!/usr/bin/env python3
"""Setup helper for eac-docker. Detects optical drives and generates docker-compose.yml."""

import os
import platform
import re
import subprocess
import sys
from pathlib import Path

COMPOSE_TEMPLATE = """\
services:
  eac:
    image: dockurr/windows
    container_name: eac
    environment:
      VERSION: "ltsc10"
      DISK_SIZE: "{disk_size}"
      RAM_SIZE: "{ram_size}"
      CPU_CORES: "{cpu_cores}"
      USERNAME: "user"
      PASSWORD: "eac"
      ARGUMENTS: "{qemu_args}"
    privileged: true
    devices:
      - /dev/kvm
{devices}
    ports:
      - "8006:8006"
      - "3389:3389/tcp"
      - "3389:3389/udp"
    cap_add:
      - NET_ADMIN
    volumes:
      - ./storage:/storage
      - ./shared:/shared
      - ./oem:/oem
    restart: unless-stopped
    stop_grace_period: 2m
"""


def run(cmd):
    """Run a command and return stdout, or empty string on failure."""
    try:
        return subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL, text=True).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


def find_optical_drives():
    """Find optical drives and return a list of dicts with device info."""
    drives = []

    # Find block devices that are CD/DVD (type 'rom')
    for entry in Path("/sys/class/block").iterdir():
        devtype_path = entry / "device" / "type"
        if devtype_path.exists() and devtype_path.read_text().strip() == "5":  # type 5 = CD-ROM
            dev_name = entry.name
            dev_path = f"/dev/{dev_name}"
            model = ""
            vendor = ""
            usb_vendor_id = None
            usb_product_id = None

            model_path = entry / "device" / "model"
            vendor_path = entry / "device" / "vendor"
            if model_path.exists():
                model = model_path.read_text().strip()
            if vendor_path.exists():
                vendor = vendor_path.read_text().strip()

            # Walk up the sysfs tree to find if this is a USB device
            device_path = (entry / "device").resolve()
            current = device_path
            while current != Path("/"):
                id_vendor = current / "idVendor"
                id_product = current / "idProduct"
                if id_vendor.exists() and id_product.exists():
                    usb_vendor_id = id_vendor.read_text().strip()
                    usb_product_id = id_product.read_text().strip()
                    break
                current = current.parent

            drives.append({
                "name": dev_name,
                "path": dev_path,
                "vendor": vendor,
                "model": model,
                "usb_vendor_id": usb_vendor_id,
                "usb_product_id": usb_product_id,
                "is_usb": usb_vendor_id is not None,
            })

    return drives


def check_platform():
    """Check OS, architecture, and detect VMs/containers. Returns True if all checks pass."""
    ok = True

    # Check OS
    if sys.platform != "linux":
        os_name = {"darwin": "macOS", "win32": "Windows"}.get(sys.platform, sys.platform)
        print(f"ERROR: This tool requires Linux. Detected: {os_name}")
        print("       dockur/windows uses KVM which is only available on Linux.\n")
        ok = False

    # Check architecture
    arch = platform.machine()
    if arch not in ("x86_64", "AMD64"):
        print(f"ERROR: This tool requires x86-64. Detected: {arch}")
        print("       dockur/windows runs a Windows VM which requires x86-64.\n")
        ok = False

    # Detect if running inside a VM (nested virtualization required)
    hypervisor = ""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        content = cpuinfo.read_text()
        if "hypervisor" in content:
            # Try to identify the hypervisor
            hypervisor = run("systemd-detect-virt 2>/dev/null") or "unknown"

    dmi_product = Path("/sys/class/dmi/id/product_name")
    if not hypervisor and dmi_product.exists():
        product = dmi_product.read_text().strip().lower()
        vm_indicators = ["virtual", "vmware", "kvm", "qemu", "xen", "hyperv", "parallels", "bochs"]
        if any(indicator in product for indicator in vm_indicators):
            hypervisor = product

    if hypervisor:
        print(f"WARNING: Running inside a virtual machine ({hypervisor}).")
        print("         Nested virtualization must be enabled for KVM to work.")
        print("         Performance may be degraded.\n")

    # Detect if running inside a container
    in_container = False
    if Path("/.dockerenv").exists():
        in_container = True
        container_type = "Docker"
    elif Path("/run/.containerenv").exists():
        in_container = True
        container_type = "Podman"
    else:
        cgroup = Path("/proc/1/cgroup")
        if cgroup.exists():
            cgroup_text = cgroup.read_text()
            if any(s in cgroup_text for s in ("docker", "lxc", "kubepods", "containerd")):
                in_container = True
                container_type = "container"

    if in_container:
        print(f"ERROR: Running inside a {container_type}.")
        print("       This tool must run on the host system, not inside a container.")
        print("       It needs direct access to hardware devices and Docker.\n")
        ok = False

    return ok


def check_kvm():
    """Check if /dev/kvm is available."""
    if not Path("/dev/kvm").exists():
        print("WARNING: /dev/kvm not found. The VM will run without hardware")
        print("         acceleration and will be extremely slow.")
        print("         Ensure KVM is enabled and your user has access.\n")
        return False
    return True


def check_eac_installer():
    """Check if the EAC installer is in the oem directory."""
    oem_dir = Path(__file__).parent / "oem"
    if (oem_dir / "EAC_Setup.exe").exists():
        print("EAC installer found: oem/EAC_Setup.exe")
        return True

    # Check for any exe that looks like an EAC installer
    for f in oem_dir.glob("*.exe"):
        print(f"Found installer: oem/{f.name}")
        if input("  Use this as the EAC installer? [Y/n] ").strip().lower() != "n":
            f.rename(oem_dir / "EAC_Setup.exe")
            print("  Renamed to oem/EAC_Setup.exe")
            return True

    print("WARNING: No EAC installer found in oem/")
    print("         Download from https://exactaudiocopy.de/ and place it in oem/ as EAC_Setup.exe")
    print("         You can also install EAC manually through the browser interface.\n")
    return False


def prompt_choice(prompt, options, default=0):
    """Prompt user to pick from a list. Returns the chosen index."""
    for i, opt in enumerate(options):
        marker = " (default)" if i == default else ""
        print(f"  [{i + 1}] {opt}{marker}")
    while True:
        raw = input(f"{prompt} [1-{len(options)}]: ").strip()
        if not raw:
            return default
        try:
            choice = int(raw) - 1
            if 0 <= choice < len(options):
                return choice
        except ValueError:
            pass
        print("  Invalid choice, try again.")


def prompt_value(prompt, default):
    """Prompt for a value with a default."""
    raw = input(f"{prompt} [{default}]: ").strip()
    return raw if raw else default


def main():
    print("=" * 50)
    print("  EAC Docker Setup")
    print("=" * 50)
    print()

    script_dir = Path(__file__).parent
    os.chdir(script_dir)

    # Check platform compatibility
    if not check_platform():
        if input("Continue anyway? [y/N] ").strip().lower() != "y":
            sys.exit(1)
        print()

    # Check prerequisites
    check_kvm()
    check_eac_installer()

    # Detect optical drives
    print("Scanning for optical drives...")
    drives = find_optical_drives()

    if not drives:
        print("No optical drives detected.")
        print("You can still run the VM and configure the drive later.\n")
        qemu_args = ""
        device_lines = ""
    elif len(drives) == 1:
        drive = drives[0]
        label = f"{drive['vendor']} {drive['model']}".strip() or drive['name']
        usb_tag = " (USB)" if drive['is_usb'] else ""
        print(f"Found optical drive: {label}{usb_tag} at {drive['path']}\n")
        drive_idx = 0
    else:
        print(f"Found {len(drives)} optical drives:\n")
        options = []
        for d in drives:
            label = f"{d['vendor']} {d['model']}".strip() or d['name']
            usb_tag = " (USB)" if d['is_usb'] else ""
            options.append(f"{label}{usb_tag} at {d['path']}")
        drive_idx = prompt_choice("Select drive", options)
        print()

    if drives:
        drive = drives[drive_idx]
        if drive["is_usb"]:
            vid = drive["usb_vendor_id"]
            pid = drive["usb_product_id"]
            print(f"USB drive detected: vendor=0x{vid}, product=0x{pid}")
            print("Using USB host passthrough (recommended for USB drives).\n")
            qemu_args = f"-device usb-host,vendorid=0x{vid},productid=0x{pid}"
            device_lines = "      - /dev/bus/usb"
        else:
            print("Non-USB (SATA/IDE) drive detected.")
            print("Using block device passthrough.\n")
            qemu_args = (
                f"-drive if=none,id=cdrom0,format=raw,media=cdrom,file={drive['path']} "
                f"-device ide-cd,drive=cdrom0,bus=ide.1"
            )
            device_lines = f"      - {drive['path']}"

    # VM resource configuration
    print("VM Configuration:")
    ram_size = prompt_value("  RAM size", "4G")
    cpu_cores = prompt_value("  CPU cores", "2")
    disk_size = prompt_value("  Disk size", "32G")
    print()

    # Generate docker-compose.yml
    compose_content = COMPOSE_TEMPLATE.format(
        disk_size=disk_size,
        ram_size=ram_size,
        cpu_cores=cpu_cores,
        qemu_args=qemu_args,
        devices=device_lines,
    )

    compose_path = script_dir / "docker-compose.yml"
    if compose_path.exists():
        print("docker-compose.yml already exists.")
        if input("Overwrite? [y/N] ").strip().lower() != "y":
            print("Aborted. No changes made.")
            return

    compose_path.write_text(compose_content)
    print("Wrote docker-compose.yml\n")

    # Summary
    print("=" * 50)
    print("  Setup Complete")
    print("=" * 50)
    print()
    print("To start the VM:")
    print("  docker compose up -d")
    print()
    print("Then open http://localhost:8006 in your browser.")
    print()
    if not (script_dir / "oem" / "EAC_Setup.exe").exists():
        print("Don't forget to place the EAC installer in oem/EAC_Setup.exe")
        print("before the first launch for automatic installation.")
        print()


if __name__ == "__main__":
    main()
