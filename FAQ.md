# FAQ

## No computer handy

Join the CardputerZero to a phone hotspot. SSH from the Termius app on that phone. The username is the one from the first-boot wizard.

## SSH says connection refused

The SSH server is not running. On the device:

```bash
sudo systemctl enable --now ssh
```

## Finding the device IP

The phone hotspot client list shows it. On the device, `hostname -I` prints its addresses. Use that address in Termius.

## Getting the .deb onto the device from a phone

Open the GitHub Actions run for **Build arm64 deb** and download the `grok-bots-arm64` artifact. Unzip it. In Termius, use the paperclip to upload the `.deb`. The file lands in `/tmp` under a random name. `ls -lt /tmp/*.deb` shows it.

## Permission denied when you type the path

Typing `/tmp/something.deb` asks the shell to run that file. Install it:

```bash
sudo apt install /tmp/<file>.deb
```

## apt says Unsupported file

The path is wrong or incomplete. Use a glob:

```bash
sudo apt install /tmp/abcd*.deb
```

## Installing Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --hostname=cardputer
```

`tailscale up` prints a URL. Open it and log in. The app then reads this device's MagicDNS name from `tailscale status --json`.

## Saving the key without it showing

```bash
mkdir -p ~/.config/grok-bots/keys
read -rs KEY
printf '%s' "$KEY" > ~/.config/grok-bots/keys/<bot-id>
chmod 600 ~/.config/grok-bots/keys/<bot-id>
unset KEY
wc -c ~/.config/grok-bots/keys/<bot-id>
```

`read -rs` waits with no echo. Press Enter after the paste. `wc -c` prints the length. The filename is the bot's `id`.

## Port 47615 is busy

Find the owner:

```bash
sudo ss -ltnp | grep 47615
ps -o args= -p <pid>
```

Stop that program, then open Grok Bots again. The reply port is 47615 because 8765 is already used by RaspyJack's `device_server` on some devices.

## Replies never arrive

The listener has to be on `0.0.0.0`, not `127.0.0.1`. A listener on `127.0.0.1` only accepts connections from the device itself, so the bot's reply never shows up. This package binds `0.0.0.0`.

The bot also has to reach the MagicDNS name over Tailscale. The device rejects any source outside Tailscale (`100.64.0.0/10` and `fd7a:115c:a1e0::/48`), including a phone-hotspot LAN address. Keep the app open until the reply arrives. Quitting stops the listener.

## After an upgrade

Hold **ESC** until the app quits, then open Grok Bots again. APPLaunch keeps the old process until it exits.

## More than one bot

Send every device message through one bot and let that bot call the others, or give each bot its own webhook and a key file at `~/.config/grok-bots/keys/<bot-id>`.
