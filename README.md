# eac-docker

Run [Exact Audio Copy](https://exactaudiocopy.de/) in Docker with browser-based GUI access.

Uses [dockur/windows](https://github.com/dockur/windows) to run a Windows 10 LTSC VM inside Docker via QEMU/KVM, ensuring full compatibility with AccurateRip and all EAC features.

## Prerequisites

- Docker and Docker Compose
- KVM support (`/dev/kvm` must exist — requires a bare-metal host or VM with nested virtualization)
- A CD/DVD drive (typically `/dev/sr0`)

## Quick Start

1. Download the EAC installer from [exactaudiocopy.de](https://exactaudiocopy.de/) and place it in the `oem/` directory as `EAC_Setup.exe`.

2. Start the container:
   ```bash
   docker compose up -d
   ```

3. Open [http://localhost:8006](http://localhost:8006) in your browser.

4. On first launch, Windows will install automatically (~10-15 minutes). EAC will be installed automatically afterward if the installer was placed in `oem/`.

5. If EAC's silent install prompts for input, complete it manually through the browser interface.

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

The default configuration passes `/dev/sr0` to the VM as an IDE CD-ROM device. If your drive is not detected:

### USB Optical Drive

Find your drive's vendor and product IDs:
```bash
lsusb
```

Then update `docker-compose.yml`:
```yaml
environment:
  ARGUMENTS: "-device usb-host,vendorid=0xXXXX,productid=0xYYYY"
devices:
  - /dev/kvm
  - /dev/bus/usb
```

### Privileged Mode (Fallback)

If neither method works, add to the service in `docker-compose.yml`:
```yaml
privileged: true
```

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
