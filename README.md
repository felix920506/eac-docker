# eac-docker

Run [Exact Audio Copy](https://exactaudiocopy.de/) in Docker with browser-based GUI access.

Uses [dockur/windows](https://github.com/dockur/windows) to run a Windows 10 LTSC VM inside Docker via QEMU/KVM, ensuring full compatibility with AccurateRip and all EAC features.

## Prerequisites

- Linux on x86-64 (bare metal recommended)
- Docker and Docker Compose
- KVM support (`/dev/kvm` must exist)
- A CD/DVD drive

## Quick Start

### Option 1: Setup Script (Recommended)

The setup script automatically detects your optical drive, checks system compatibility, and generates the correct `docker-compose.yml`:

```bash
git clone https://github.com/felix920506/eac-docker.git
cd eac-docker
python3 setup.py
```

The script will:
- Verify your system is compatible (Linux, x86-64, not inside a VM or container)
- Detect your CD/DVD drive and configure passthrough (USB drives are auto-detected)
- Prompt for VM resource settings (RAM, CPU, disk size)
- Generate `docker-compose.yml` with the correct values

Then download the EAC installer from [exactaudiocopy.de](https://exactaudiocopy.de/), place it in `oem/` as `EAC_Setup.exe`, and start the container:

```bash
docker compose up -d
```

### Option 2: Prebuilt Image

Pull the prebuilt image from GHCR:

```bash
docker pull ghcr.io/felix920506/eac-docker:latest
```

Create a `docker-compose.yml` (adjust the USB vendor/product IDs for your drive):

```yaml
services:
  eac:
    image: ghcr.io/felix920506/eac-docker:latest
    container_name: eac
    environment:
      VERSION: "ltsc10"
      DISK_SIZE: "32G"
      RAM_SIZE: "4G"
      CPU_CORES: "2"
      USERNAME: "user"
      PASSWORD: "eac"
      ARGUMENTS: "-device usb-host,vendorid=0xXXXX,productid=0xYYYY"
    privileged: true
    devices:
      - /dev/kvm
      - /dev/bus/usb
    ports:
      - "8006:8006"
      - "3389:3389/tcp"
      - "3389:3389/udp"
    cap_add:
      - NET_ADMIN
    volumes:
      - ./storage:/storage
      - ./shared:/shared
    restart: unless-stopped
    stop_grace_period: 2m
```

Find your USB optical drive's vendor and product IDs with `lsusb`, then replace `0xXXXX` and `0xYYYY` above.

Start the container:

```bash
docker compose up -d
```

### First Launch

1. Open [http://localhost:8006](http://localhost:8006) in your browser.
2. On first launch, Windows will install automatically (~10-15 minutes).
3. EAC will be installed automatically if the installer was placed in `oem/`. Otherwise, install it manually through the browser interface.

## Usage

### Ripping CDs

1. Insert a CD into your drive.
2. Open EAC in the Windows VM via the browser.
3. Configure EAC's output directory to `C:\Users\user\Desktop\Shared\` (or the Shared folder on the desktop).
4. Ripped files will appear in the `shared/` directory on the host.

### File Sharing

- **Host to VM**: Place files in `./shared/` — they appear in the Shared folder on the Windows desktop.
- **VM to Host**: Save files to the Shared folder in Windows — they appear in `./shared/` on the host.

### Remote Desktop

RDP is available on port `3389` as an alternative to the browser interface. Connect with:
- Username: `user`
- Password: `eac`

## CD Drive Passthrough

The setup script handles this automatically. For manual configuration:

### USB Optical Drive (Recommended)

Find your drive's vendor and product IDs:
```bash
lsusb
```

Then set in `docker-compose.yml`:
```yaml
environment:
  ARGUMENTS: "-device usb-host,vendorid=0xXXXX,productid=0xYYYY"
devices:
  - /dev/kvm
  - /dev/bus/usb
```

### SATA/IDE Drive

```yaml
environment:
  ARGUMENTS: "-drive if=none,id=cdrom0,format=raw,media=cdrom,file=/dev/sr0 -device ide-cd,drive=cdrom0,bus=ide.1"
devices:
  - /dev/kvm
  - /dev/sr0
```

Note: SATA/IDE passthrough is untested and may not work with audio CDs. USB passthrough is recommended.

## Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `VERSION` | `ltsc10` | Windows version |
| `DISK_SIZE` | `32G` | Virtual disk size |
| `RAM_SIZE` | `4G` | VM memory |
| `CPU_CORES` | `2` | VM CPU cores |
| `USERNAME` | `user` | Windows username |
| `PASSWORD` | `eac` | Windows password |

## Persistence

The Windows installation is persisted in `./storage/`. Subsequent starts take 30-60 seconds instead of 10-15 minutes.

To reset the VM, delete the `storage/` directory and restart.
