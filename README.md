# Darkroom – Raspberry Pi Fujifilm X100V Wireless Sync

Darkroom is a small Python-based service that runs on a Raspberry Pi and:

- Receives photos **wirelessly** from a Fujifilm X100V into a local inbox on the Pi.
- Moves them into a designated **iCloud Drive shared folder** (the single source of truth).
- Cleans up local storage on the Pi so it only acts as a **temporary buffer**.
- Exposes a simple CLI (`darkroom`) you can trigger from your phone (via SSH or optional HTTP).

The goal is to make it effortless for you and your wife to see new photos in a shared iCloud folder without ever plugging the camera into a computer.

---

## Components

- `darkroom` CLI
  - `darkroom status` – show inbox size, last sync stats, and iCloud mount status.
  - `darkroom organize` – (optional) rearrange inbox into date-based folders.
  - `darkroom sync` – move inbox photos into iCloud, verify, and delete local copies.
  - `darkroom all` – run `organize` (if desired) + `sync` in one go.
- **Inbox watcher / sync logic**
  - Treats the Pi inbox as a transient staging area.
  - Tracks already-synced files to avoid duplicates using filename + size (and destination checks).
- **State & logging**
  - Simple JSON state file for de-duplication and basic stats.
  - Log file under `~/darkroom_data/logs/darkroom.log`.

---

## Runtime layout on the Pi

By default:

- Inbox (wireless transfers arrive here): `~/darkroom_data/inbox/`
- State files: `~/darkroom_data/state/`
- Logs: `~/darkroom_data/logs/`
- iCloud target mount: `/mnt/icloud/FromX100V/`

All locations can be overridden with environment variables:

- `DARKROOM_BASE_DIR` – base directory for `inbox/`, `state/`, and `logs/`.
- `DARKROOM_INBOX_DIR` – override inbox directory.
- `DARKROOM_STATE_DIR` – override state directory.
- `DARKROOM_LOG_DIR` – override logs directory.
- `DARKROOM_ICLOUD_DIR` – override iCloud destination directory.

---

## 1. Install on Raspberry Pi

1. Ensure Python 3.9+ and `pip` are installed on the Pi.
2. Clone or copy this repository to the Pi, e.g. `/home/pi/darkroom`.
3. (Recommended) Create a virtualenv:

   ```bash
   cd ~/darkroom
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Create runtime directories:

   ```bash
   mkdir -p ~/darkroom_data/inbox ~/darkroom_data/state ~/darkroom_data/logs
   ```

---

## 2. Configure wireless transfer (camera → Pi)

Darkroom assumes the X100V can send files over Wi‑Fi to a folder on or reachable by the Pi.

### 2.1. Expose a share from the Pi

One common approach is to have the Pi present a network share (e.g. SMB/Samba) that looks like a “computer” on your Wi‑Fi:

1. Install Samba on the Pi (run these manually on the Pi):

   ```bash
   sudo apt update
   sudo apt install -y samba
   ```

2. Create a directory to use as the camera’s drop folder:

   ```bash
   mkdir -p ~/darkroom_data/camera_inbox
   ```

3. Add a Samba share (high-level outline):

   - Edit `/etc/samba/smb.conf` and add a section like:

     ```ini
     [x100v]
     path = /home/pi/darkroom_data/camera_inbox
     browseable = yes
     read only = no
     guest ok = yes
     create mask = 0775
     directory mask = 0775
     ```

   - Restart Samba:

     ```bash
     sudo systemctl restart smbd
     ```

4. Set `DARKROOM_INBOX_DIR` to point at this folder (or just use `~/darkroom_data/camera_inbox` directly as your inbox).

> Note: Samba configuration details can vary by distro and security preferences. Adjust according to your network and comfort level.

### 2.2. Configure the Fujifilm X100V

On the camera:

- Use the **PC AutoSave** / wireless backup feature (exact menu names may vary by firmware).
- Add a new destination pointing at your Pi:
  - Use the Pi’s hostname or IP.
  - Use the `x100v` share created above.
- Test by taking a photo and triggering the transfer; you should see files appear in `~/darkroom_data/camera_inbox` on the Pi.

Once this is working, Darkroom treats everything in the inbox as “new photos” to be organized and synced.

---

## 3. Connect the Pi inbox to iCloud

Darkroom assumes iCloud is the **source of truth**; the Pi only buffers files.

Because there is no first-party iCloud client for Linux, the most robust setup is:

1. On an always-on Mac (or other Apple device):
   - Ensure iCloud Drive is enabled.
   - Create a folder in iCloud Drive, e.g. `FromX100V`.
   - Share it with your wife so you both see the photos.

2. Share that `FromX100V` folder from the Mac to your home network via SMB.

3. On the Pi, mount that SMB share at `/mnt/icloud/FromX100V` (or similar), e.g. via `/etc/fstab` or a manual `mount` command.

4. Set `DARKROOM_ICLOUD_DIR` (if needed) to the mount point path.

The end result:

- Camera → Pi inbox (wireless).
- Pi → mounted iCloud-backed folder.
- iCloud syncs the folder for you and your wife.

---

## 4. Using the `darkroom` CLI

### 4.1. Running locally

Within your virtualenv, you can run the CLI module directly:

```bash
cd ~/darkroom
source .venv/bin/activate
python -m darkroom.cli status
python -m darkroom.cli all
```

Or, create a small wrapper script so you can run plain `darkroom`:

```bash
./scripts/darkroom status
./scripts/darkroom all
```

Ensure the script is executable:

```bash
chmod +x scripts/darkroom
```

You can also add `~/darkroom/scripts` to your `PATH` so `darkroom` works from anywhere.

### 4.2. Commands

- **`darkroom status`**
  - Shows:
    - Number of photos currently in the Pi inbox.
    - Last sync time and counts (synced / skipped / errors).
    - Whether the iCloud destination folder is reachable.

- **`darkroom organize`** (optional)
  - Rearranges files in the inbox into date-based subfolders (`YYYY/MM/DD/filename.ext`) based on file modification time.
  - Idempotent: running it multiple times is safe; files already in the right place are left alone.

- **`darkroom sync`**
  - For each file in the inbox:
    - Checks the state file to see if it was already synced (by relative path + file size).
    - If a matching file already exists at the destination with the same size, it is treated as a duplicate and the inbox copy is removed.
    - Otherwise:
      - Copies the file to the iCloud folder using a temporary file and then an atomic rename.
      - On success, deletes the inbox copy and records it in the state.

- **`darkroom all`**
  - Runs `organize` (if you want date-based structure) and then `sync` in one go.

---

## 5. Remote control from your phone

### 5.1. SSH-based control (recommended)

1. Enable SSH on your Pi.
2. From your iPhone (or other phone), install an SSH client (e.g. Termius) or use the iOS Shortcuts app’s SSH action.
3. Define shortcuts such as:

- **“Sync Fuji Camera Now”**

  ```bash
  ssh pi@your-pi-hostname "cd ~/darkroom && source .venv/bin/activate && ./scripts/darkroom all"
  ```

- **“Check Camera Sync Status”**

  ```bash
  ssh pi@your-pi-hostname "cd ~/darkroom && source .venv/bin/activate && ./scripts/darkroom status"
  ```

The CLI is designed to produce human-readable output that works well over SSH.

### 5.2. Optional HTTP API (future enhancement)

If desired, you can later wrap the `darkroom` operations in a small HTTP API using Flask/FastAPI so iOS Shortcuts can call URLs instead of SSH. That is not implemented yet but the `AppController`/CLI structure is designed so it can be added cleanly.

---

## 6. Automation and cron/systemd

You can schedule automatic syncs so photos are pulled into iCloud without manual intervention.

### 6.1. Example cron job

Run `darkroom all` every 30 minutes:

```bash
crontab -e
```

Add a line (adjust paths as needed):

```cron
*/30 * * * * cd /home/pi/darkroom && . .venv/bin/activate && ./scripts/darkroom all >> /home/pi/darkroom_data/logs/cron.log 2>&1
```

### 6.2. systemd timer (optional)

For more control and reliability, you can create a `systemd` service + timer that runs `darkroom all` periodically. This README keeps it simple with cron, but systemd is a good option if you are comfortable with it.

---

## 7. Logging and troubleshooting

- Logs are written to:
  - `~/darkroom_data/logs/darkroom.log`
- If something goes wrong:
  - Run `darkroom status` to check inbox size and iCloud mount health.
  - Check `darkroom.log` for detailed messages and stack traces.

---

## 8. Safety and de-duplication

- The Pi is a **transient buffer**:
  - Files are only kept on the Pi until they’re safely in iCloud.
  - On a successful sync, inbox copies are deleted.
- De-duplication:
  - Darkroom tracks synced files using the relative inbox path and file size, and it also checks the destination file.
  - If a file with the same relative path and size already exists at the destination, the inbox copy is treated as a duplicate and removed.
  - If a filename collision occurs with a different size, Darkroom writes a suffixed filename (e.g. `_2`) to avoid overwriting.

---

## 9. What’s not implemented

- Direct USB tethering or control of the X100V.
- Formatting or wiping the camera card from the Pi.
- Direct interaction with the official Fujifilm SDK.

Those are deliberate safety and simplicity choices. The camera handles shooting and optional in-camera formatting; Darkroom focuses purely on **file flow and organization** between the Pi and iCloud.

