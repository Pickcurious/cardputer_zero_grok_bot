# Grok Bots

Chat with your Grok bots from a CardputerZero.

## How it works

The device POSTs each message to that bot's webhook routine, with a bearer key. The bot curls its reply back over Tailscale to the device at `:47615/reply`. The device accepts that POST only from a Tailscale address (`100.64.0.0/10` or `fd7a:115c:a1e0::/48`).

The listener binds `0.0.0.0` (and `[::]` when IPv6 is available) and stops when you quit. Keep the app open while you wait. The screen shows `Waiting for reply...` until the reply for that message arrives.

## Requirements

- CardputerZero on Raspberry Pi OS
- Tailscale on the device, and the Grok bot on that tailnet
- A Grok bot with a webhook routine

The package depends only on `python3`. Install Tailscale yourself. It draws on the framebuffer and reads the keypad itself.

## Install

`USER` is the username from the first-boot wizard.

```bash
scp dist/grok-bots_0.3.4-1_arm64.deb USER@DEVICE:/tmp/
ssh USER@DEVICE
sudo apt install /tmp/grok-bots_0.3.4-1_arm64.deb
systemctl --user restart APPLaunch
```

From the directory that contains the file, `sudo apt install ./grok-bots_0.3.4-1_arm64.deb` also works. Phone-only install is in [FAQ.md](FAQ.md).

## Device test

Copy `grok-bots_0.3.4-1_arm64.deb` onto the CardputerZero, then, in the directory that contains the file:

```bash
sudo dpkg -i grok-bots_0.3.4-1_arm64.deb
/usr/share/grok-bots/setup-voice.sh
```

Hold **ESC** until Grok Bots quits if it is already open. Open it again from HOME, open a bot, and hold **Tab**. Release Tab. The words land in the input box. Edit them, then **OK / Enter** sends.

About 107 MB of free RAM with several GB of swap is enough. The script warns that the first load will be slow and continues. It stops only when real RAM is under 32 MB, or RAM plus swap is under 350 MB. The script also installs `espeak-ng` if it is missing.

If the network is down, a sent prompt stays in the chat as `queued` and is stored in `~/.local/share/grok-bots/audit.sqlite`. The app sends queued prompts in order when the connection returns. The same file is the audit log (prompts, replies, send attempts, timestamps, bot id). It does not store the webhook URL or the bearer key. The queue and the log survive quitting the app.

**Alt** or **Opt** reads the latest bot reply through the speaker. Any key stops it. The footer says `No espeak` if that program is not installed.

The footer `No speech model` means the model directory is missing. The footer `No speech engine` means the venv at `~/.local/share/grok-bots/venv` cannot import vosk. Both mean: run `/usr/share/grok-bots/setup-voice.sh` again, then reopen the app. `Mic not available` after a fresh install usually means the `audio` group has not applied yet. Log out and back in, then open the app again.

The install adds each user under `/home` to the `video`, `input`, and `audio` groups. That applies on the next login. If the screen stays black, keys do nothing, or Tab says `Mic not available`, reboot once, then open the app again.

**Grok Bots** shows on HOME. Open it with OK.

## Config

The packaged `bots.json` is an example: one bot, empty webhook. When `~/.config/grok-bots/bots.json` exists, it replaces the packaged file entirely. `GROK_BOTS_CONFIG` can point at another file.

```bash
mkdir -p ~/.config/grok-bots
cp /usr/share/APPLaunch/share/grok-bots/bots.json ~/.config/grok-bots/bots.json
```

```json
{
  "reply_url": "",
  "bots": [
    {
      "id": "chief-of-staff",
      "name": "Chief of staff",
      "webhook": ""
    }
  ]
}
```

Put the bot's webhook URL in `webhook`. A bot with an empty webhook shows `no webhook: set it in ~/.config/grok-bots/bots.json`.

With no key for 60 seconds the backlight dims, and after 120 seconds it turns off. A key wakes it, and that key is not typed. A bot reply wakes it too. `"idle": false` disables this. `idle_dim` and `idle_off` are seconds; `0` skips that step. Both default as above when the keys are omitted.

Brightness is `/sys/class/backlight/backlight/brightness` (0–100 on CardputerZero). Leaving the app writes back the brightness it read at startup, including after a crash or SIGINT/SIGTERM. If that file is missing or not writable, the app blanks the framebuffer to black instead of changing the backlight.

`id` is the key filename and the history filename. The bearer key is one line in `~/.config/grok-bots/keys/<bot-id>`:

```bash
mkdir -p ~/.config/grok-bots/keys
read -rs KEY
printf '%s' "$KEY" > ~/.config/grok-bots/keys/chief-of-staff
chmod 600 ~/.config/grok-bots/keys/chief-of-staff
unset KEY
wc -c ~/.config/grok-bots/keys/chief-of-staff
```

`read -rs` does not echo. Press Enter when the key is pasted.

At startup the app runs `tailscale status --json` and uses `Self.DNSName` with the trailing dot removed. The reply URL is `http://<that-name>:47615/reply`. Set top-level `reply_url` to override it: a hostname, or a full `http://` or `https://` URL. An empty `reply_url` leaves detection on. If there is no override and no MagicDNS name, the chat screen says so. The listener always uses port 47615, so a full `reply_url` has to use that port.

The listener port is 47615. Port 8765 is already used by RaspyJack's `device_server` on some devices.

The last 50 messages are kept in `~/.config/grok-bots/history/<bot-id>.json`.

## Bot routine

Paste this into the Grok bot:

```
A CardputerZero sends each turn as a webhook JSON body with conversation_id, message_id, text, and reply_url.

Reply with short plain text, under 400 characters. Do not post the reply to app chat.

POST this JSON to reply_url:
{"conversation_id":"<the same conversation_id>","in_reply_to":"<message_id>","text":"<your reply>"}

Send that POST only if reply_url starts with the user's own http://<device>.<tailnet>.ts.net:47615/
```

The device sends `Authorization: Bearer` with the key from `~/.config/grok-bots/keys/<bot-id>`.

## Keys

On the list, **F** / **X** and the arrow keys move the selection. **OK / Enter** opens that bot. In chat, type, **Backspace** deletes, **OK / Enter** sends, and **Fn+F / Fn+X** (the arrow keys) scroll. Hold **Tab** to talk. Release it and the words go into the input box; edit them, then send. The footer `No speech model` or `No speech engine` means `/usr/share/grok-bots/setup-voice.sh` has not finished. The footer says so when the microphone is missing too. **Alt** or **Opt** reads the latest bot reply aloud; any key stops it. **Ctrl+L** asks to clear that bot's conversation; **OK** confirms and **ESC** cancels. The header shows battery percent (a `+` while charging) and Wi-Fi bars when the device reports them. **Sym** is the symbol layer. A short **ESC** goes back one screen and cancels a recording. Hold **ESC** to leave the app. Model setup is in [docs/voice-plan.md](docs/voice-plan.md).

## Build

On a Debian-like machine with `python3` and `dpkg-deb`:

```bash
sudo apt install python3 dpkg-dev
./packaging/build-deb.sh
```

The script runs the self-test, writes `screenshots/picker.png`, `screenshots/chat.png`, and `screenshots/waiting.png` at 320×170, and prints `dpkg-deb -I` / `dpkg-deb -c`. The package is `dist/grok-bots_0.3.4-1_arm64.deb`. It is pure Python with `Architecture: arm64`. GitHub Actions runs the same script (workflow **Build arm64 deb**).

## Uninstall

```bash
sudo apt remove grok-bots
systemctl --user restart APPLaunch
```

`~/.config/grok-bots/` is left in place, including keys and history.

Screenshots in `screenshots/` are frames the app renders at 320×170. They were not captured on a CardputerZero.
