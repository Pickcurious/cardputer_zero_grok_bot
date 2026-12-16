# Voice input

Hold **Tab** in the chat to dictate. Release Tab and the words land in the input box. Edit them, then OK / Enter sends. Nothing is sent on its own.

This note is the hardware and speech-to-text research behind that behavior. It was not timed on a CardputerZero. Speed figures below say which machine they came from.

## Microphone

Both units have the same built-in microphone.

| Unit | SKU | Microphone |
| --- | --- | --- |
| CardputerZero (Kickstarter) | C154 / C154-B | 1x MEMS, into the ES8389 codec |
| CardputerZero Lite (Kickstarter) | C155 / C155-B | same |
| CardputerZero v1.0 | C154-V1 | same, on the shared spec |

The product page lists the ES8389 codec, one MEMS microphone, the AW8737A amplifier, a 1 W 8 ohm speaker, and a 3.5 mm TRRS jack as family hardware. The comparison table is the list of differences. Lite drops the 8 MP camera, the BMI270, the BMM150, and the included 32 GB card. The microphone is not one of those rows.

https://docs.m5stack.com/en/CardputerZero

The user guide calls out Lite limits by name: Lite has no built-in camera, and Compass does not run on Lite. Rec, Music, and Piano are not marked that way.

https://docs.m5stack.com/en/compute/cardputerzero/usage

`PYG6_MIC_SW` on the M5IOE1 expander selects CTIA or OMTP for the **jack** microphone. It is not a power switch for the MEMS. Low is CTIA, high is OMTP.

https://docs.m5stack.com/en/CardputerZero

https://docs.m5stack.com/en/protocol/C154/I2C

The app still has to survive a unit with no capture device. The footer says `No microphone` and the process keeps running.

## Codec and ALSA name

The codec on the product page and the pin map is the Everest ES8389 at I2C `0x10`. I2S pins are G20 DIN, G19 LRCK, G18 BCLK, G21 DOUT. Speaker enable is CM0 G24. Headphone detect is G17.

https://docs.m5stack.com/en/CardputerZero

The peripheral guide on the CardputerZero Template wiki was taken from a running board. ALSA card 0 is:

```text
0 [ES8389Audio    ]: cardputerzero-a - ES8389-Audio
```

Playback and capture are both device 0. `arecord -l` shows card `ES8389Audio`, device `0`. The same page's schematic note says "ES8390" on schematic page 10. The name Linux exposes, and the name on the product page, is ES8389. Record against `ES8389Audio`.

https://github.com/CardputerZero/Template/wiki/Peripheral-Development-Guide

Plug device string used when the default device does not accept the format:

```text
plughw:CARD=ES8389Audio,DEV=0
```

`plughw` resamples. The codec's native stream in the guide is 48000 Hz, S16_LE, stereo. Vosk wants 16000 Hz, S16_LE, mono.

## How to record

The guide's capture command is `arecord` from `alsa-utils` (Debian trixie has 1.2.14-1, and that package ships `arecord`):

```bash
arecord -f S16_LE -r 48000 -c 2 -d 3 /tmp/audio-test.wav
```

https://github.com/CardputerZero/Template/wiki/Peripheral-Development-Guide

https://packages.debian.org/trixie/alsa-utils

That command uses the default PCM and does not pass `-D`. The same guide says to prefer PipeWire on Raspberry Pi and to open the hardware device only when the app needs a fixed format. Python 3.13 has no ALSA module in the standard library (`ossaudiodev` is gone). This app stays on the standard library and starts `arecord` in a subprocess.

Push-to-talk asks for 16 kHz mono, which is what the speech model consumes:

```bash
arecord -q -D default -f S16_LE -r 16000 -c 1 -t wav -d 15 /tmp/in.wav
```

`default` goes through PipeWire when the image is set up that way. If that write is empty or too small to be a wav, the app tries `plughw:CARD=ES8389Audio,DEV=0` once. Fifteen seconds is the cap. Releasing Tab sends SIGINT so `arecord` closes the wav. No card in `/proc/asound/cards` and `/proc/asound/pcm` means `No microphone`. `arecord` missing means `No recorder` (`sudo apt install alsa-utils`). A capture card that will not open means `Mic not available`.

`/dev/snd` is group `audio`. The package's `postinst` adds each `/home` user to `video`, `input`, and `audio`. Group membership applies on the next login. An install that predates this change needs:

```bash
sudo usermod -aG audio "$USER"
```

Then log in again.

## Speech to text

The CPU is the RP3A0: four Cortex-A53 cores at 1 GHz, 512 MB LPDDR2. That is the same class as a Raspberry Pi Zero 2 W. There is no GPU worth using for these models.

https://docs.m5stack.com/en/CardputerZero

### On device

| Option | Disk | Runtime RAM | Accuracy | Speed on this CPU | License |
| --- | --- | --- | --- | --- | --- |
| Vosk `vosk-model-small-en-us-0.15` | 40 MB zip | about 300 MB, vendor figure | 9.85% WER librispeech test-clean, 10.38% tedlium | about realtime to 1.5x once loaded (estimate, see below) | Apache 2.0 |
| whisper.cpp `tiny` / `tiny.en` | 75 MiB (f16) | about 273 MB | better than the small Vosk model on clean speech | several times realtime here (estimate) | MIT weights |
| whisper.cpp `base` / `base.en` | 142 MiB (f16) | about 388 MB | better still | slower than tiny, and the RAM does not fit next to the OS | MIT weights |

Vosk's own model page: small models are for phones and Raspberry Pis, around 50 MB on disk and about 300 MB at runtime. The English small model row is 40 MB, the WER numbers above, Apache 2.0, "Lightweight wideband model for Android and RPi".

https://alphacephei.com/vosk/models

The aarch64 wheel is small. GitHub release v0.3.45 lists `vosk-0.3.45-py3-none-manylinux2014_aarch64.whl` at 2.3 MB. The core deb does not depend on it.

https://github.com/alphacep/vosk-api/releases/tag/v0.3.45

Vosk speed is not a CardputerZero measurement. On a Raspberry Pi 3B (four A53 cores at 1.2 GHz) a 60 second file took about 90 seconds until the recording was 16 kHz, after which the reporter said it ran in real time. The Vosk maintainer said a Pi 3B+ runs in real time. This SoC is the same cores at 1.0 GHz, so a short clip should land around real time to roughly 1.5x after the model is resident. The first press also reads the model off the microSD and allocates the runtime. That pause is once per process.

https://github.com/alphacep/vosk-api/issues/331

whisper.cpp's memory table is tiny 75 MiB / ~273 MB, base 142 MiB / ~388 MB, small ~852 MB. Small does not fit.

https://github.com/ggml-org/whisper.cpp

Those whisper speeds were measured on a Raspberry Pi 4 (Cortex-A72), which is a faster core than this A53:

- tiny.en, one 11 second clip, 4 threads: 8.5 seconds
- tiny.en real-time factor about 0.39 on a 90 second clip, base.en about 0.74

https://dakpro.github.io/project_feeds/low_power_speech_recognition/week2_1

https://github.com/DakPro/low_power_speech_recognition

The whisper.cpp author also shows tiny.en streaming on a Pi 4 only after cutting the audio context (`-ac 512`) and stepping every 4 to 7.5 seconds.

https://github.com/ggml-org/whisper.cpp/discussions/166

A Zero 2 W writeup, same SoC class, expects quantized tiny.en at about 3x to 8x slower than real time and says those figures were not measured on the board. Base and larger are called impractical there. Scaling the Pi 4 times by the core gap (A72 at 1.5 GHz versus A53 at 1 GHz) lands in that same neighborhood: a five second sentence on tiny can take on the order of 10 to 25 seconds, and base adds a model that wants ~388 MB plus the OS inside 512 MB.

https://www.bigiron.cc/guides/offline-stt-and-tts-on-a-raspberry-pi-zero-2-w-what-fits-in-512mb

300 MB for Vosk is already tight next to Raspberry Pi OS and the launcher. The gate counts `MemAvailable` plus `SwapFree`. It refuses when real RAM is under 32 MB, or when RAM plus swap is under 350 MB, and the footer says `Not enough memory`. Under 300 MB of real RAM it warns that the first load will be slow and continues, including on a unit with about 107 MB free and several GB of swap. `MemoryError` is caught and shows `Voice failed`. A kernel OOM kill cannot be caught.

### A service

Sending the clip to a hosted recognizer needs a network and an API key. No key is added here, and none belongs in the repo. A paid service waits for an explicit yes.

OpenAI's deprecated `whisper-1` transcription price is $0.006 per minute of audio. Ten seconds is a fraction of a cent. The blocker is the key and the extra account, not the cents.

https://developers.openai.com/api/docs/models/whisper-1

Other hosted recognizers (Google, Groq's Whisper tier, and similar) are the same shape: an account, a key, and a price or a quota. A free quota is still a key. The Grok bot webhook this app already uses takes text, not audio. Pointing audio at that bot would change the routine and can spend the owner's model usage. That is out of this change.

### Store size

`czdev publish` rejects a deb above 2 GiB, which is the GitHub release-asset cap. The check is in AppBuilder `scripts/czdev/publish.py`.

https://github.com/CardputerZero/AppBuilder/blob/main/scripts/czdev/publish.py

Debs are release assets, not git files. GitHub Pages stays under its 1 GB site cap because it serves metadata only. The apt pool already contains `agentzero_0.1.1_arm64.deb` at 70.6 MB, so a 40 MB model is inside what the store has shipped. The web upload path is also bounded by Cloudflare's request-body limit; the dev portal does not publish a second number.

https://github.com/CardputerZero/packages

https://github.com/CardputerZero/dev-portal

https://github.com/CardputerZero/packages/releases/tag/apt-pool

The core `grok-bots` package stays `Depends: python3`. The model and the Vosk wheel are not in it.

## Recommendation

Use Vosk `vosk-model-small-en-us-0.15`, installed beside the app, not inside it.

- Free, Apache 2.0, no API key.
- 40 MB on disk and a 2.3 MB aarch64 wheel. The store cap is 2 GiB, and 70.6 MB packages are already live. Keeping them out of the core deb leaves the package a Python script.
- It is the model Vosk ships for a Raspberry Pi. On this 1 GHz A53 a short sentence should come back around real time to 1.5x after the first load. whisper.cpp tiny is more accurate and slower here. whisper.cpp base wants ~388 MB and is the wrong resident for 512 MB.
- Word error on clean read speech is about 10%. The MEMS mic in a room will be worse. The text goes into the input box so a wrong word can be fixed before send.

Do not add whisper.cpp, and do not add a cloud key, unless a later test on the device shows Vosk is too slow or too wrong to edit.

### Install on the device

The core deb does not contain the model. Version 0.3.4-1 ships `/usr/share/grok-bots/setup-voice.sh`. Run it as the device user, not root. It checks free memory and disk, creates `~/.local/share/grok-bots/venv`, installs the `vosk` package into that venv, and downloads `vosk-model-small-en-us-0.15` from alphacephei.com into `~/.config/grok-bots/vosk-model`. Debian's externally managed Python refuses a system-wide pip install, so the app launcher uses the venv interpreter when that file exists. The app also adds that venv's `site-packages` if it is started with system `python3`.

`sudo` runs only when `unzip` or `python3-venv` is missing. Running the script again skips work that is already done.

The app accepts either `~/.config/grok-bots/vosk-model/conf/model.conf` or one model directory unzipped inside that folder. `GROK_BOTS_VOSK_MODEL` can point at the model directory.

Vosk's install page still says Python 3.5 through 3.9. Trixie is Python 3.13. The aarch64 wheel is a cffi binding (`py3-none`). The script prints `vosk import ok` when the venv can import it. If it cannot, the footer says `No speech engine`.

https://alphacephei.com/vosk/install

### Device test

From the directory that contains the deb:

```bash
sudo dpkg -i grok-bots_0.3.4-1_arm64.deb
/usr/share/grok-bots/setup-voice.sh
```

Hold ESC until Grok Bots quits if it is already open. Open it from HOME, open a bot, and hold Tab. Release Tab. The words land in the input box. Edit them, then OK / Enter sends.

A unit with about 107 MB `MemAvailable` and several GB of `SwapFree` gets a warning and the script continues. The same numbers let Tab start in the app. The footer `Low RAM, first load slow` appears after a transcript when real RAM is under 300 MB.

The footer `No speech model` means `$HOME/.config/grok-bots/vosk-model` has no `conf/model.conf`. The footer `No speech engine` means `~/.local/share/grok-bots/venv` cannot import vosk. Run `/usr/share/grok-bots/setup-voice.sh` again, then reopen the app. `Mic not available` after install usually means the `audio` group is not active yet. Log out and back in.

## What the prototype does

- Chat screen only. Hold Tab (`KEY_TAB`, Linux code 15). Tab is a labeled key: the user guide uses it to lock HOME and to open menus. This app does not use it for anything else. Letters still type. Enter still sends.
- Release Tab to stop the recording and transcribe. Esc cancels and does not insert text.
- The transcript is appended to the input box, capped at 400 characters. It is not posted to the webhook.
- Footer, and the process keeps running:
  - `No microphone` when `/proc/asound` has no capture card
  - `No speech model` when the Vosk directory is absent. Run `/usr/share/grok-bots/setup-voice.sh`.
  - `No speech engine` when the venv cannot import `vosk`. Run `/usr/share/grok-bots/setup-voice.sh`.
  - `No recorder` when `arecord` is not installed
  - `Mic not available` when the device will not open
  - `Not enough memory` when real RAM is under 32 MB, or RAM plus swap is under 350 MB
  - `Low RAM, first load slow` after a transcript when real RAM is under 300 MB and swap covers the rest
  - `Heard nothing` for an empty result or a tap that was too short
  - `Voice failed` if transcription raises
  - `Recording` and `Transcribing` while the work is in flight
- The model is loaded on first use and kept for the next press. A missing piece never imports a hard dependency into the package. `Depends` stays `python3`.
- Store listing permission `microphone` is true because the app opens the mic when the optional pieces are present. This branch is not a store submission.

https://docs.m5stack.com/en/compute/cardputerzero/usage

https://github.com/CardputerZero/launcher/blob/master/docs/current-implementation-and-components.md
