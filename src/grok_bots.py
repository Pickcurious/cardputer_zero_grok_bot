#!/usr/bin/env python3
"""CardputerZero: pick a Grok bot and chat with it."""

import ipaddress
import json
import os
import queue
import socket
import sqlite3
import subprocess
import struct
import sys
import threading
import urllib.error
import urllib.request
import uuid
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import font

SCREEN_W = 320
SCREEN_H = 170

BG = (16, 18, 24)
HEADER = (22, 32, 48)
FOOTER = (12, 14, 20)
LINE = (44, 54, 72)
INK = (242, 244, 248)
MUTED = (168, 176, 190)
SELECT = (36, 58, 92)
AMBER = (224, 160, 32)
CARD = (244, 241, 234)
ICON_BG = (22, 48, 82)
BAR = (120, 146, 168)
ME = (176, 214, 255)
BOT_INK = (244, 236, 220)
ERR = (255, 150, 128)
INPUT_BG = (28, 34, 46)

HEADER_H = 28
FOOTER_H = 24
ROW_H = 30
INPUT_H = 22

KEY_ESC = 1
KEY_BACKSPACE = 14
KEY_ENTER = 28
KEY_LEFTCTRL = 29
KEY_F = 33
KEY_L = 38
KEY_LEFTSHIFT = 42
KEY_Z = 44
KEY_X = 45
KEY_C = 46
KEY_RIGHTSHIFT = 54
KEY_SPACE = 57
KEY_RIGHTCTRL = 97
KEY_KPENTER = 96
KEY_UP = 103
KEY_PAGEUP = 104
KEY_LEFT = 105
KEY_RIGHT = 106
KEY_DOWN = 108
KEY_PAGEDOWN = 109
KEY_DELETE = 111
KEY_TAB = 15
KEY_LEFTALT = 56
KEY_LEFTMETA = 125

SHIFT_KEYS = {KEY_LEFTSHIFT, KEY_RIGHTSHIFT}
CTRL_KEYS = {KEY_LEFTCTRL, KEY_RIGHTCTRL}
DELETE_KEYS = {KEY_BACKSPACE, KEY_DELETE}
SCROLL_OLDER = {KEY_UP, KEY_LEFT, KEY_PAGEUP}
SCROLL_NEWER = {KEY_DOWN, KEY_RIGHT, KEY_PAGEDOWN}

# Symbol-layer codes the tca8418 driver emits after Sym. These are not US
# punctuation: code 26 is "!" here, and "[" on a USB keyboard.
SYM = {
    26: "!", 27: "@", 39: "#", 40: "$", 41: "%", 43: "^",
    51: "&", 52: "*", 53: "(", 94: ")",
    55: "~", 69: "`",
    70: "_", 71: "-", 72: "+", 73: "=",
    74: "[", 75: "]", 76: "{", 77: "}",
    79: ";", 80: ":", 81: "'", 82: '"',
    83: "<", 85: ">", 86: "\\", 89: "|",
    90: ",", 91: ".", 92: "/", 93: "?",
}
LETTERS = {
    16: "q", 17: "w", 18: "e", 19: "r", 20: "t", 21: "y", 22: "u", 23: "i", 24: "o", 25: "p",
    30: "a", 31: "s", 32: "d", 33: "f", 34: "g", 35: "h", 36: "j", 37: "k", 38: "l",
    44: "z", 45: "x", 46: "c", 47: "v", 48: "b", 49: "n", 50: "m",
}
DIGITS = {2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6", 8: "7", 9: "8", 10: "9", 11: "0"}
DIGIT_SHIFT = {2: "!", 3: "@", 4: "#", 5: "$", 6: "%", 7: "^", 8: "&", 9: "*", 10: "(", 11: ")"}

REPLY_HOST = "0.0.0.0"
REPLY_PORT = 47615
TAILSCALE_V4 = ipaddress.ip_network("100.64.0.0/10")
TAILSCALE_V6 = ipaddress.ip_network("fd7a:115c:a1e0::/48")
NO_WEBHOOK = "no webhook: set it in ~/.config/grok-bots/bots.json"
NO_REPLY_HOST = "No reply host. Connect Tailscale, or set reply_url in ~/.config/grok-bots/bots.json"
WAITING = "Waiting for reply..."
MAX_BODY = 16 * 1024
MAX_INPUT = 400
MAX_TEXT = 4000
MAX_MEMORY = 200
MAX_DISK = 50
CHAT_HINT = "OK send  Tab talk  Alt say  Ctrl+L  ESC"
SPEAK_KEYS = {KEY_LEFTALT, KEY_LEFTMETA}
SPEAKING = "Speaking"
NOTHING_TO_READ = "Nothing to read"
NO_ESPEAK = "No espeak"
QUEUED = "queued"
CLEAR_HINT = "clear? OK confirm   ESC cancel"
# BQ27220 gauge. APPLaunch reads these in cp0_lvgl_bq27220.cpp.
POWER_SUPPLY_ROOT = "/sys/class/power_supply"
WIRELESS_PATH = "/proc/net/wireless"
STATUS_REFRESH_SEC = 15
VOICE_RECORDING = "Recording"
VOICE_WORKING = "Transcribing"
VOICE_NO_MIC = "No microphone"
VOICE_NO_MODEL = "No speech model"
VOICE_NO_ENGINE = "No speech engine"
VOICE_NO_RECORDER = "No recorder"
VOICE_NONE = "Heard nothing"
VOICE_FAIL = "Voice failed"
VOICE_UNAVAILABLE = "Mic not available"
VOICE_FULL = "Input full"
VOICE_MEMORY = "Not enough memory"
VOICE_SLOW = "Low RAM, first load slow"
MAX_VOICE_SEC = 15
# Under 32 MB of real RAM, or under 350 MB of RAM plus swap, voice is refused.
# Under 300 MB of real RAM is a warning: swap can still hold the model.
VOICE_RAM_FLOOR_KB = 32 * 1024
VOICE_RAM_WARN_KB = 300 * 1024
VOICE_MIN_TOTAL_KB = 350 * 1024
_MISSING = object()
VOICE_NOTES = (
    CHAT_HINT,
    CLEAR_HINT,
    VOICE_RECORDING,
    VOICE_WORKING,
    VOICE_NO_MIC,
    VOICE_NO_MODEL,
    VOICE_NO_ENGINE,
    VOICE_NO_RECORDER,
    VOICE_NONE,
    VOICE_FAIL,
    VOICE_UNAVAILABLE,
    VOICE_FULL,
    VOICE_MEMORY,
    VOICE_SLOW,
    SPEAKING,
    NOTHING_TO_READ,
    NO_ESPEAK,
    QUEUED,
)

PREV_KEYS = {KEY_UP, KEY_F, KEY_LEFT, KEY_Z}
NEXT_KEYS = {KEY_DOWN, KEY_X, KEY_RIGHT, KEY_C}
CONFIRM_KEYS = {KEY_ENTER, KEY_KPENTER}

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "bots.json")


class Surface:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.buf = bytearray(width * height * 3)

    def fill(self, x, y, w, h, color):
        if w <= 0 or h <= 0:
            return
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        row = bytes(color) * (x1 - x0)
        stride = self.w * 3
        for py in range(y0, y1):
            start = py * stride + x0 * 3
            self.buf[start:start + len(row)] = row

    def png(self):
        return encode_png(self.w, self.h, self.buf)


def text_width(text, face):
    glyphs = face["glyphs"]
    fallback = glyphs[ord("?")]
    width = 0
    for ch in text:
        width += glyphs.get(ord(ch), fallback)[0]
    return width


def fit_text(text, face, max_width):
    if text_width(text, face) <= max_width:
        return text
    ellipsis = "..."
    trimmed = text
    while trimmed and text_width(trimmed + ellipsis, face) > max_width:
        trimmed = trimmed[:-1]
    return (trimmed + ellipsis) if trimmed else ellipsis


def draw_text(surf, x, y, text, color, face):
    glyphs = face["glyphs"]
    fallback = glyphs[ord("?")]
    height = face["height"]
    for ch in text:
        advance, xoff, width, raw = glyphs.get(ord(ch), fallback)
        if width:
            for row in range(height):
                py = y + row
                if py < 0 or py >= surf.h:
                    continue
                row_off = row * width
                for col in range(width):
                    cover = raw[row_off + col]
                    if not cover:
                        continue
                    px = x + xoff + col
                    if px < 0 or px >= surf.w:
                        continue
                    i = (py * surf.w + px) * 3
                    if cover >= 250:
                        surf.buf[i:i + 3] = bytes(color)
                    else:
                        inv = 255 - cover
                        surf.buf[i] = (color[0] * cover + surf.buf[i] * inv) // 255
                        surf.buf[i + 1] = (color[1] * cover + surf.buf[i + 1] * inv) // 255
                        surf.buf[i + 2] = (color[2] * cover + surf.buf[i + 2] * inv) // 255
        x += advance
    return x


def _chunks(word, face, max_width):
    if text_width(word, face) <= max_width:
        return [word]
    parts = []
    buf = ""
    for ch in word:
        trial = buf + ch
        if buf and text_width(trial, face) > max_width:
            parts.append(buf)
            buf = ch
        else:
            buf = trial
    if buf:
        parts.append(buf)
    return parts or [""]


def wrap_text(text, face, max_width):
    lines = []
    for paragraph in str(text).split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        current = ""
        for word in words:
            for piece in _chunks(word, face, max_width):
                trial = (current + " " + piece) if current else piece
                if current and text_width(trial, face) > max_width:
                    lines.append(current)
                    current = piece
                else:
                    current = trial
        if current:
            lines.append(current)
    return lines


def prefixed_lines(prefix, text, face, width):
    body_w = max(8, width - text_width(prefix, face))
    parts = wrap_text(text, face, body_w) or [""]
    pad = " " * len(prefix)
    lines = [prefix + parts[0]]
    lines.extend(pad + part for part in parts[1:])
    return lines


def draw_footer(surf, label):
    top = SCREEN_H - FOOTER_H
    surf.fill(0, top, SCREEN_W, FOOTER_H, FOOTER)
    surf.fill(0, top, SCREEN_W, 1, LINE)
    face = font.SMALL
    label = fit_text(label, face, SCREEN_W - 16)
    x = (SCREEN_W - text_width(label, face)) // 2
    y = top + (FOOTER_H - face["height"]) // 2
    draw_text(surf, x, y, label, MUTED, face)


def _read_sysfs(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except OSError:
        return None


def parse_battery(capacity, status):
    if capacity is None:
        return None
    text = str(capacity).strip()
    if not text or not text.lstrip("-").isdigit():
        return None
    percent = int(text)
    if percent < 0 or percent > 100:
        return None
    charging = isinstance(status, str) and status.strip() == "Charging"
    return {"percent": percent, "charging": charging}


def _battery_dirs(root):
    try:
        names = os.listdir(root)
    except OSError:
        return []
    ranked = []
    for name in names:
        if not name or name.startswith("."):
            continue
        directory = os.path.join(root, name)
        if not os.path.isdir(directory):
            continue
        if _read_sysfs(os.path.join(directory, "type")) != "Battery":
            continue
        low = name.lower()
        if "bq27220" in low:
            score = 2
        elif "bq27" in low:
            score = 1
        else:
            score = 0
        ranked.append((-score, name, directory))
    ranked.sort()
    return [item[2] for item in ranked]


def read_battery(root=POWER_SUPPLY_ROOT):
    try:
        for directory in _battery_dirs(root):
            parsed = parse_battery(
                _read_sysfs(os.path.join(directory, "capacity")),
                _read_sysfs(os.path.join(directory, "status")),
            )
            if parsed is not None:
                return parsed
    except OSError:
        return None
    return None


def _wifi_bars(percent):
    if percent >= 80:
        return 4
    if percent >= 55:
        return 3
    if percent >= 30:
        return 2
    if percent > 0:
        return 1
    return 0


def _wifi_percent(link):
    if link <= 0:
        return 0
    if link > 70:
        return 100 if link > 100 else link
    return (link * 100) // 70


def parse_wireless(text):
    if not isinstance(text, str):
        return None
    best = None
    for line in text.splitlines():
        raw = line.strip()
        if not raw or raw.startswith("Inter") or raw.startswith("face") or ":" not in raw:
            continue
        _name, rest = raw.split(":", 1)
        parts = rest.split()
        if len(parts) < 2:
            continue
        token = parts[1].rstrip(".")
        if not token.lstrip("-").isdigit():
            continue
        link = int(token)
        if best is None or link > best:
            best = link
    if best is None:
        return {"connected": False, "bars": 0, "percent": 0}
    percent = _wifi_percent(best)
    if percent <= 0:
        return {"connected": False, "bars": 0, "percent": 0}
    return {"connected": True, "bars": _wifi_bars(percent), "percent": percent}


def read_wifi(path=WIRELESS_PATH):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return None
    return parse_wireless(text)


def poll_status(state, now, power_root=None, wireless_path=None):
    last = state.get("status_at")
    if last is not None and now - last < STATUS_REFRESH_SEC:
        return False
    try:
        battery = read_battery(power_root or POWER_SUPPLY_ROOT)
        wifi = read_wifi(wireless_path or WIRELESS_PATH)
    except OSError:
        return False
    changed = battery != state.get("battery") or wifi != state.get("wifi")
    state["battery"] = battery
    state["wifi"] = wifi
    state["status_at"] = now
    return changed


def _battery_label(battery):
    mark = "+" if battery.get("charging") else ""
    return "{}%{}".format(battery["percent"], mark)


def _status_width(battery, wifi):
    width = 0
    if wifi is not None:
        width += 11
    if battery is not None:
        if width:
            width += 6
        width += text_width(_battery_label(battery), font.SMALL)
    return width


def _draw_wifi(surf, x, wifi):
    heights = (4, 7, 10, 13)
    base = 8 + 13
    filled = wifi["bars"] if wifi.get("connected") else 0
    for index, height in enumerate(heights):
        color = INK if index < filled else LINE
        surf.fill(x + index * 3, base - height, 2, height, color)


def _draw_status(surf, right, battery, wifi):
    if battery is not None:
        label = _battery_label(battery)
        width = text_width(label, font.SMALL)
        x = right - width
        y = (HEADER_H - font.SMALL["height"]) // 2
        color = AMBER if battery.get("charging") else INK
        draw_text(surf, x, y, label, color, font.SMALL)
        right = x - 6
    if wifi is not None:
        _draw_wifi(surf, right - 11, wifi)


def draw_header(surf, title, side, battery=None, wifi=None):
    surf.fill(0, 0, SCREEN_W, HEADER_H, HEADER)
    surf.fill(0, HEADER_H - 1, SCREEN_W, 1, LINE)
    face = font.UI
    y = (HEADER_H - face["height"]) // 2
    side_w = text_width(side, face) if side else 0
    stat_w = _status_width(battery, wifi)
    gap = 8 if stat_w and side_w else 0
    right_w = side_w + stat_w + gap
    title_max = SCREEN_W - 20 - (right_w + 12 if right_w else 0)
    if stat_w and title_max < 48:
        battery = None
        wifi = None
        stat_w = 0
        gap = 0
        right_w = side_w
        title_max = SCREEN_W - 20 - (right_w + 12 if right_w else 0)
    draw_text(surf, 10, y, fit_text(title, face, title_max), INK, face)
    if stat_w:
        status_right = SCREEN_W - 10 - (side_w + gap if side_w else 0)
        _draw_status(surf, status_right, battery, wifi)
    if side:
        draw_text(surf, SCREEN_W - 10 - side_w, y, side, AMBER, face)


def visible_rows():
    return (SCREEN_H - HEADER_H - FOOTER_H) // ROW_H


def draw_list(surf, state):
    surf.fill(0, 0, SCREEN_W, SCREEN_H, BG)
    bots = state["bots"]
    count = len(bots)
    side = "{}/{}".format(state["index"] + 1, count) if count else "0"
    draw_header(surf, "Grok Bots", side, state.get("battery"), state.get("wifi"))
    body_top = HEADER_H
    if state["message"]:
        y = body_top + 8
        for line in wrap_text(state["message"], font.UI, SCREEN_W - 20):
            draw_text(surf, 10, y, line, INK, font.UI)
            y += font.UI["height"] + 2
    elif not bots:
        draw_text(surf, 10, body_top + 10, "No bots in config", INK, font.UI)
    else:
        rows = visible_rows()
        index = state["index"]
        scroll = state["scroll"]
        if index < scroll:
            scroll = index
        if index >= scroll + rows:
            scroll = index - rows + 1
        state["scroll"] = scroll
        for row in range(rows):
            bot_index = scroll + row
            if bot_index >= count:
                break
            y = body_top + row * ROW_H
            selected = bot_index == index
            if selected:
                surf.fill(0, y, SCREEN_W, ROW_H, SELECT)
                surf.fill(0, y, 4, ROW_H, AMBER)
            name = fit_text(bots[bot_index]["name"], font.UI, SCREEN_W - 24)
            text_y = y + (ROW_H - font.UI["height"]) // 2
            draw_text(surf, 14, text_y, name, INK if selected else MUTED, font.UI)
    draw_footer(surf, "F/X select    OK open    ESC back")


def config_home():
    return os.path.join(os.path.expanduser("~"), ".config", "grok-bots")


def safe_id(bot):
    raw = bot.get("id")
    if isinstance(raw, str) and raw.strip():
        text = raw.strip()
    else:
        text = str(bot.get("name", "bot")).strip().lower()
    cleaned = []
    for ch in text:
        cleaned.append(ch if ch.isalnum() or ch in "-_." else "-")
    out = "".join(cleaned).strip(".-")
    return out or "bot"


def missing_key_text(bot_id):
    return "no key: put it in ~/.config/grok-bots/keys/" + bot_id


def key_char(code, shift):
    if code in SYM:
        return SYM[code]
    if code in LETTERS:
        ch = LETTERS[code]
        return ch.upper() if shift else ch
    if code in DIGITS:
        return DIGIT_SHIFT[code] if shift else DIGITS[code]
    if code == KEY_SPACE:
        return " "
    return None


def visible_chat_rows():
    top = HEADER_H + 2
    body = SCREEN_H - FOOTER_H - INPUT_H - top
    pitch = font.SMALL["height"] + 1
    return max(1, body // pitch)


def transcript_lines(chat):
    face = font.SMALL
    width = SCREEN_W - 16
    lines = []
    for msg in chat["messages"]:
        if msg["role"] == "me":
            color, prefix = ME, "me  "
        elif msg["role"] == "error":
            color, prefix = ERR, ""
        else:
            color, prefix = BOT_INK, "bot "
        for line in prefixed_lines(prefix, msg["text"], face, width):
            lines.append((color, line))
        if msg.get("status") == "queued":
            lines.append((AMBER, QUEUED))
    if chat["pending"]:
        lines.append((AMBER, WAITING))
    return lines


def draw_input(surf, text):
    y = SCREEN_H - FOOTER_H - INPUT_H
    surf.fill(0, y, SCREEN_W, INPUT_H, INPUT_BG)
    surf.fill(0, y, SCREEN_W, 1, LINE)
    face = font.SMALL
    prompt = "> "
    cursor_w = 6
    max_w = SCREEN_W - 16 - text_width(prompt, face) - cursor_w
    shown = text
    while shown and text_width(shown, face) > max_w:
        shown = shown[1:]
    ty = y + (INPUT_H - face["height"]) // 2
    end = draw_text(surf, 8, ty, prompt, AMBER, face)
    end = draw_text(surf, end, ty, shown, INK, face)
    surf.fill(end + 1, ty + 1, 2, face["height"] - 2, AMBER)


def chat_notice(state, bot):
    if not str(bot.get("webhook") or "").strip():
        return NO_WEBHOOK
    if not state.get("reply_url"):
        return NO_REPLY_HOST
    if not has_key(state, bot):
        return missing_key_text(safe_id(bot))
    return None


def draw_notice(surf, text):
    y = HEADER_H + 10
    for line in wrap_text(text, font.SMALL, SCREEN_W - 16):
        draw_text(surf, 8, y, line, INK, font.SMALL)
        y += font.SMALL["height"] + 3


def draw_chat(surf, state):
    surf.fill(0, 0, SCREEN_W, SCREEN_H, BG)
    bot = state["bots"][state["index"]]
    draw_header(surf, bot["name"], "", state.get("battery"), state.get("wifi"))
    notice = chat_notice(state, bot)
    if notice:
        draw_notice(surf, notice)
        draw_footer(surf, "ESC back")
        return
    chat = ensure_chat(state, bot)
    lines = transcript_lines(chat)
    top = HEADER_H + 2
    pitch = font.SMALL["height"] + 1
    room = visible_chat_rows()
    max_scroll = max(0, len(lines) - room)
    if chat["scroll"] > max_scroll:
        chat["scroll"] = max_scroll
    start = max(0, len(lines) - room - chat["scroll"])
    y = top
    for color, text in lines[start:start + room]:
        draw_text(surf, 8, y, text, color, font.SMALL)
        y += pitch
    draw_input(surf, chat["input"])
    if chat.get("confirm_clear"):
        hint = CLEAR_HINT
    else:
        hint = state.get("voice_status") or state.get("server_error") or CHAT_HINT
    draw_footer(surf, hint)


def render(state):
    surf = Surface(SCREEN_W, SCREEN_H)
    if state["screen"] == "chat" and state["bots"]:
        draw_chat(surf, state)
    else:
        draw_list(surf, state)
    return surf


def nudge_scroll(chat, delta):
    count = len(transcript_lines(chat))
    room = visible_chat_rows()
    max_scroll = max(0, count - room)
    nxt = min(max_scroll, max(0, chat["scroll"] + delta))
    if nxt == chat["scroll"]:
        return False
    chat["scroll"] = nxt
    return True


def clear_chat(state, bot):
    chat = ensure_chat(state, bot)
    bot_id = safe_id(bot)
    chat["messages"] = []
    chat["scroll"] = 0
    chat["confirm_clear"] = False
    save_history(state, bot_id, [])
    drop_outbox(state, bot_id)
    return True



def voice_model_dir():
    override = os.environ.get("GROK_BOTS_VOSK_MODEL")
    if override:
        return override
    return os.path.join(config_home(), "vosk-model")


def is_vosk_model(path):
    return bool(path) and os.path.isfile(os.path.join(path, "conf", "model.conf"))


def resolve_model_dir(path):
    if is_vosk_model(path):
        return path
    try:
        names = sorted(os.listdir(path))
    except OSError:
        return None
    found = []
    for name in names:
        child = os.path.join(path, name)
        if is_vosk_model(child):
            found.append(child)
    if len(found) == 1:
        return found[0]
    return None


def parse_alsa_cards(cards_text):
    found = []
    for line in str(cards_text).splitlines():
        stripped = line.strip()
        if "[" not in stripped or "]" not in stripped:
            continue
        num_text, rest = stripped.split("[", 1)
        num_text = num_text.strip()
        if not num_text.isdigit():
            continue
        card_id = rest.split("]", 1)[0].strip()
        if card_id:
            found.append((int(num_text), card_id))
    return found


def parse_capture_cards(pcm_text):
    nums = []
    for line in str(pcm_text).splitlines():
        stripped = line.strip()
        if ":" not in stripped:
            continue
        head = stripped.split(":", 1)[0].strip()
        if "-" not in head:
            continue
        card_text = head.split("-", 1)[0]
        if not card_text.isdigit() or "capture" not in stripped:
            continue
        tail = stripped.split("capture", 1)[1].strip()
        digits = ""
        for ch in tail:
            if ch.isdigit():
                digits += ch
            elif digits:
                break
        if digits and int(digits) > 0:
            nums.append(int(card_text))
    return nums


def choose_capture_card(cards, capture_nums):
    capture = set(capture_nums)
    ranked = [(num, card_id) for num, card_id in cards if num in capture]
    if not ranked:
        return None
    for _num, card_id in ranked:
        if "ES8389" in card_id.upper():
            return card_id
    return ranked[0][1]


def alsa_plug(card_id):
    return "plughw:CARD={},DEV=0".format(card_id)


def capture_device(cards_path="/proc/asound/cards", pcm_path="/proc/asound/pcm"):
    try:
        with open(cards_path, encoding="utf-8", errors="replace") as fh:
            cards = fh.read()
        with open(pcm_path, encoding="utf-8", errors="replace") as fh:
            pcm = fh.read()
    except OSError:
        return None
    card_id = choose_capture_card(parse_alsa_cards(cards), parse_capture_cards(pcm))
    if not card_id:
        return None
    return alsa_plug(card_id)


def meminfo_kb(text, label):
    prefix = label if str(label).endswith(":") else str(label) + ":"
    for line in str(text).splitlines():
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[1].isdigit():
            return int(parts[1])
    return None


def mem_available_kb(text):
    return meminfo_kb(text, "MemAvailable:")


def _memory_text(text):
    if text is not None:
        return text
    try:
        with open("/proc/meminfo", encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def memory_budget(text=None):
    """'refuse', 'slow', or 'ok'. Missing meminfo does not block voice."""
    raw = _memory_text(text)
    if raw is None:
        return "ok"
    avail = meminfo_kb(raw, "MemAvailable:")
    if avail is None:
        return "ok"
    swap = meminfo_kb(raw, "SwapFree:")
    if swap is None:
        swap = 0
    if avail < VOICE_RAM_FLOOR_KB or avail + swap < VOICE_MIN_TOTAL_KB:
        return "refuse"
    if avail < VOICE_RAM_WARN_KB:
        return "slow"
    return "ok"


def memory_too_low(text=None):
    return memory_budget(text) == "refuse"


def memory_slow(text=None):
    return memory_budget(text) == "slow"


def venv_site_packages(root=None):
    """site-packages for the optional voice venv. One Python version lives there."""
    if root is None:
        root = os.path.join(
            os.path.expanduser("~"), ".local", "share", "grok-bots", "venv", "lib"
        )
    try:
        names = os.listdir(root)
    except OSError:
        return None
    found = []
    for name in names:
        if not name.startswith("python"):
            continue
        site = os.path.join(root, name, "site-packages")
        if os.path.isdir(site):
            found.append(site)
    if not found:
        return None
    return sorted(found)[0]


def vosk_module():
    import importlib

    site = venv_site_packages()
    if site and site not in sys.path:
        sys.path.insert(0, site)
    try:
        return importlib.import_module("vosk")
    except ImportError:
        return None


def explain_voice(device=_MISSING, model=_MISSING, engine=_MISSING, meminfo=_MISSING):
    if device is _MISSING:
        device = capture_device()
    if not device:
        return VOICE_NO_MIC
    if model is _MISSING:
        model = resolve_model_dir(voice_model_dir())
    if not model:
        return VOICE_NO_MODEL
    if engine is _MISSING:
        engine = vosk_module()
    if engine is None:
        return VOICE_NO_ENGINE
    if meminfo is _MISSING:
        low = memory_too_low()
    else:
        low = memory_too_low(meminfo)
    if low:
        return VOICE_MEMORY
    return None


def arecord_argv(device, path, seconds=MAX_VOICE_SEC):
    return [
        "arecord", "-q", "-D", device,
        "-f", "S16_LE", "-r", "16000", "-c", "1",
        "-t", "wav", "-d", str(int(seconds)),
        path,
    ]


def apply_voice_text(chat, text):
    words = " ".join(str(text).split())
    if not words:
        return "empty"
    current = chat.get("input") or ""
    joined = current + " " if current and not current.endswith(" ") else current
    room = MAX_INPUT - len(joined)
    if room <= 0:
        return "full"
    chat["input"] = joined + words[:room]
    if len(words) > room:
        return "trimmed"
    return "ok"


_VOSK_MODELS = {}


def transcribe_wav(path, model_dir):
    import wave

    vosk = vosk_module()
    if vosk is None:
        raise RuntimeError("no speech engine")
    try:
        vosk.SetLogLevel(-1)
    except Exception:
        pass
    key = os.path.abspath(model_dir)
    model = _VOSK_MODELS.get(key)
    if model is None:
        model = vosk.Model(key)
        _VOSK_MODELS[key] = model
    rec = vosk.KaldiRecognizer(model, 16000)
    with wave.open(path, "rb") as wf:
        if wf.getframerate() != 16000 or wf.getnchannels() != 1 or wf.getsampwidth() != 2:
            raise RuntimeError("wav must be 16 kHz mono s16")
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            rec.AcceptWaveform(data)
        raw = rec.FinalResult()
    try:
        parsed = json.loads(raw or "{}")
    except ValueError:
        parsed = {}
    text = parsed.get("text") if isinstance(parsed, dict) else ""
    return text if isinstance(text, str) else ""


def _wav_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _stop_proc(proc):
    import signal

    if proc is None or proc.poll() is not None:
        return
    try:
        proc.send_signal(signal.SIGINT)
    except OSError:
        try:
            proc.kill()
        except OSError:
            return
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            proc.kill()
        except OSError:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            return


def _record_once(state, device, path, stop):
    try:
        os.remove(path)
    except OSError:
        pass
    try:
        proc = subprocess.Popen(
            arecord_argv(device, path),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except FileNotFoundError:
        return "norecorder"
    state["voice_proc"] = proc
    try:
        while proc.poll() is None and not stop.is_set():
            stop.wait(0.1)
        _stop_proc(proc)
    finally:
        state["voice_proc"] = None
    if _wav_size(path) > 44:
        return "ok"
    return "empty"


def default_voice_runner(state, bot, stop):
    import tempfile

    cancel = state.get("voice_cancel")
    model = resolve_model_dir(voice_model_dir())
    device = capture_device()
    if not device:
        state["inbox"].put(("voice_error", VOICE_NO_MIC))
        return
    if not model:
        state["inbox"].put(("voice_error", VOICE_NO_MODEL))
        return
    if vosk_module() is None:
        state["inbox"].put(("voice_error", VOICE_NO_ENGINE))
        return
    fd, path = tempfile.mkstemp(prefix="grok-voice-", suffix=".wav")
    os.close(fd)
    try:
        if cancel is not None and cancel.is_set():
            return
        devices = ["default"]
        if device not in devices:
            devices.append(device)
        recorded = "empty"
        for item in devices:
            if cancel is not None and cancel.is_set():
                break
            recorded = _record_once(state, item, path, stop)
            if recorded == "ok" or recorded == "norecorder":
                break
            if stop.is_set():
                break
        if cancel is not None and cancel.is_set():
            return
        if recorded == "norecorder":
            state["inbox"].put(("voice_error", VOICE_NO_RECORDER))
            return
        if recorded != "ok":
            note = VOICE_NONE if stop.is_set() else VOICE_UNAVAILABLE
            state["inbox"].put(("voice_error", note))
            return
        try:
            text = transcribe_wav(path, model)
        except Exception:
            if cancel is None or not cancel.is_set():
                state["inbox"].put(("voice_error", VOICE_FAIL))
            return
        if cancel is not None and cancel.is_set():
            return
        text = " ".join(text.split())
        if not text:
            state["inbox"].put(("voice_error", VOICE_NONE))
        else:
            state["inbox"].put(("voice", safe_id(bot), text))
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _voice_guard(runner, state, bot, stop):
    try:
        runner(state, bot, stop)
    except Exception:
        cancel = state.get("voice_cancel")
        if cancel is None or not cancel.is_set():
            state["inbox"].put(("voice_error", VOICE_FAIL))
    finally:
        if state.get("voice_job") is threading.current_thread():
            state["voice_job"] = None
            state["voice_stop"] = None


def voice_press(state):
    if state.get("voice_job") is not None:
        return False
    bots = state.get("bots") or []
    index = state.get("index") or 0
    if not bots or index < 0 or index >= len(bots):
        return False
    bot = bots[index]
    if chat_notice(state, bot):
        return False
    check = state.get("voice_check")
    reason = check() if check is not None else explain_voice()
    if reason:
        state["voice_status"] = reason
        return True
    ensure_chat(state, bot)
    stop = threading.Event()
    cancel = threading.Event()
    state["voice_stop"] = stop
    state["voice_cancel"] = cancel
    state["voice_slow"] = False if check is not None else memory_slow()
    state["voice_status"] = VOICE_RECORDING
    runner = state.get("voice_runner") or default_voice_runner
    thread = threading.Thread(
        target=_voice_guard,
        args=(runner, state, bot, stop),
        name="grok-voice",
        daemon=True,
    )
    state["voice_job"] = thread
    thread.start()
    return True


def voice_release(state):
    stop = state.get("voice_stop")
    job = state.get("voice_job")
    if stop is None or job is None:
        return False
    stop.set()
    state["voice_status"] = VOICE_WORKING
    return True


def shutdown_voice(state):
    cancel = state.get("voice_cancel")
    if cancel is not None:
        cancel.set()
    stop = state.get("voice_stop")
    if stop is not None:
        stop.set()
    proc = state.get("voice_proc")
    if proc is not None and proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
    if state.get("voice_status") in (VOICE_RECORDING, VOICE_WORKING):
        state["voice_status"] = None


def on_voice_event(state, value):
    if state.get("screen") != "chat":
        return False
    bots = state.get("bots") or []
    index = state.get("index") or 0
    if bots and 0 <= index < len(bots):
        chat = state.get("chats", {}).get(safe_id(bots[index]))
        if chat and chat.get("confirm_clear"):
            return False
    if value == 2:
        return False
    if value == 1:
        return voice_press(state)
    if value == 0:
        return voice_release(state)
    return False


def _clear_voice_note(state):
    status = state.get("voice_status")
    if status and status not in (VOICE_RECORDING, VOICE_WORKING):
        state["voice_status"] = None
        return True
    return False


def speech_alive(state):
    proc = state.get("speech_proc")
    return proc is not None and proc.poll() is None


def stop_speech(state):
    proc = state.get("speech_proc")
    if proc is None:
        return False
    alive = proc.poll() is None
    if alive:
        proc.terminate()
        try:
            proc.wait(timeout=0.4)
        except subprocess.TimeoutExpired:
            proc.kill()
    state["speech_proc"] = None
    if state.get("voice_status") == SPEAKING:
        state["voice_status"] = None
    return alive


def latest_bot_text(chat):
    for msg in reversed(chat.get("messages") or []):
        if msg.get("role") == "bot" and msg.get("text"):
            return msg["text"]
    return None


def speak_latest(state, bot):
    if speech_alive(state):
        stop_speech(state)
        return True
    text = latest_bot_text(ensure_chat(state, bot))
    if not text:
        state["voice_status"] = NOTHING_TO_READ
        return True
    argv = state.get("speak_argv") or ["espeak-ng", "-s", "140"]
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, ValueError):
        state["voice_status"] = NO_ESPEAK
        return True
    try:
        proc.stdin.write(text[:MAX_TEXT].encode("utf-8"))
        proc.stdin.close()
    except OSError:
        stop_speech(state)
        state["voice_status"] = NO_ESPEAK
        return True
    state["speech_proc"] = proc
    state["voice_status"] = SPEAKING
    return True


def on_chat_key(state, code, shift, repeat, ctrl=False):
    bot = state["bots"][state["index"]]
    if chat_notice(state, bot):
        return False
    if state.get("voice_job") is not None:
        return False
    cleared = _clear_voice_note(state)
    chat = ensure_chat(state, bot)
    if code in SPEAK_KEYS and not chat.get("confirm_clear"):
        if repeat:
            return False
        return speak_latest(state, bot) or cleared
    if chat.get("confirm_clear"):
        if repeat:
            return False
        if code in CONFIRM_KEYS or (ctrl and code == KEY_L):
            return clear_chat(state, bot)
        return False
    if ctrl and code == KEY_L:
        if repeat:
            return False
        chat["confirm_clear"] = True
        return True
    if code in SCROLL_OLDER:
        step = visible_chat_rows() if code == KEY_PAGEUP else 1
        return nudge_scroll(chat, step) or cleared
    if code in SCROLL_NEWER:
        step = visible_chat_rows() if code == KEY_PAGEDOWN else 1
        return nudge_scroll(chat, -step) or cleared
    if code in CONFIRM_KEYS:
        if repeat:
            return cleared
        return send_chat(state, bot, sync=bool(state.get("sync_send"))) or cleared
    if code in DELETE_KEYS:
        if not chat["input"]:
            return cleared
        chat["input"] = chat["input"][:-1]
        return True
    ch = key_char(code, shift)
    if not ch or len(chat["input"]) >= MAX_INPUT:
        return cleared
    chat["input"] += ch
    return True


def on_key(state, code, shift=False, repeat=False, ctrl=False):
    if code == KEY_ESC:
        if state["screen"] == "chat" and state.get("bots"):
            bot = state["bots"][state["index"]]
            chat = state["chats"].get(safe_id(bot))
            if chat and chat.get("confirm_clear"):
                chat["confirm_clear"] = False
                return True
        if state["screen"] == "chat":
            state["screen"] = "list"
        else:
            state["quit"] = True
        return True
    if state["message"] or not state["bots"]:
        return False
    if state["screen"] == "chat":
        return on_chat_key(state, code, shift, repeat, ctrl)
    count = len(state["bots"])
    if code in PREV_KEYS:
        state["index"] = (state["index"] - 1) % count
        return True
    if code in NEXT_KEYS:
        state["index"] = (state["index"] + 1) % count
        return True
    if code in CONFIRM_KEYS:
        state["screen"] = "chat"
        ensure_chat(state, state["bots"][state["index"]])
        return True
    return False


def load_config(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not isinstance(data.get("bots"), list):
        raise ValueError("config must be an object with a bots list")
    reply = data.get("reply_url")
    if reply is not None and not isinstance(reply, str):
        raise ValueError("reply_url must be a string")
    bots = []
    for item in data["bots"]:
        if not isinstance(item, dict):
            raise ValueError("each bot must be an object")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("each bot needs a name")
        webhook = item.get("webhook", "")
        if not isinstance(webhook, str):
            raise ValueError("webhook must be a string")
        bot = dict(item)
        bot["name"] = name.strip()
        bot["webhook"] = webhook
        bots.append(bot)
    dim, off = parse_idle(data)
    return bots, reply, (dim, off)


def load_bots(path):
    bots, _reply, _idle = load_config(path)
    return bots


def resolve_config():
    override = os.environ.get("GROK_BOTS_CONFIG")
    if override:
        return override
    home = os.path.join(config_home(), "bots.json")
    if os.path.isfile(home):
        return home
    return DEFAULT_CONFIG


def format_reply_url(host):
    host = str(host or "").strip()
    if host.endswith("."):
        host = host[:-1]
    if not host or any(ch in host for ch in " /#?@:"):
        return None
    return "http://{}:{}/reply".format(host, REPLY_PORT)


def dns_from_tailscale_status(raw):
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    self_info = data.get("Self")
    if not isinstance(self_info, dict):
        return None
    name = self_info.get("DNSName")
    if not isinstance(name, str):
        return None
    name = name.strip()
    if name.endswith("."):
        name = name[:-1]
    if not name or any(ch.isspace() for ch in name):
        return None
    return name


def read_tailscale_status():
    return subprocess.check_output(
        ["tailscale", "status", "--json"],
        text=True,
        timeout=5,
        stderr=subprocess.DEVNULL,
    )


def detect_reply_host(run=None):
    if run is None:
        run = read_tailscale_status
    try:
        raw = run()
    except (OSError, subprocess.SubprocessError):
        return None
    if not isinstance(raw, str) or not raw.strip():
        return None
    return dns_from_tailscale_status(raw)


def resolve_reply_url(file_reply=None, detected_host=None):
    override = file_reply.strip() if isinstance(file_reply, str) else ""
    if override:
        if "://" in override:
            if override.startswith(("http://", "https://")):
                return override
            return None
        return format_reply_url(override)
    if detected_host:
        return format_reply_url(detected_host)
    return None


def new_state(bots, message=None):
    home = config_home()
    keys = os.environ.get("GROK_BOTS_KEYS") or os.path.join(home, "keys")
    history = os.environ.get("GROK_BOTS_HISTORY") or os.path.join(home, "history")
    return {
        "bots": bots,
        "index": 0,
        "scroll": 0,
        "screen": "list",
        "quit": False,
        "message": message,
        "chats": {},
        "inbox": queue.Queue(),
        "keys_dir": keys,
        "history_dir": history,
        "reply_url": None,
        "assume_key": False,
        "sync_send": False,
        "server_error": None,
        "idle_dim": IDLE_DIM_SEC,
        "idle_off": IDLE_OFF_SEC,
        "battery": None,
        "wifi": None,
        "status_at": None,
    }


def read_key(bot_id, keys_dir):
    if not keys_dir or not bot_id:
        return None
    path = os.path.join(keys_dir, bot_id)
    try:
        with open(path, encoding="utf-8") as fh:
            line = fh.readline().strip()
    except (OSError, UnicodeError):
        return None
    return line or None


def has_key(state, bot):
    if state.get("assume_key"):
        return True
    return read_key(safe_id(bot), state.get("keys_dir")) is not None


def ensure_chat(state, bot):
    bot_id = safe_id(bot)
    chat = state["chats"].get(bot_id)
    if chat is None:
        chat = {
            "conversation_id": stored_conversation(state, bot_id) or str(uuid.uuid4()),
            "messages": load_history(state, bot_id),
            "pending": [],
            "input": "",
            "scroll": 0,
        }
        state["chats"][bot_id] = chat
        remember_conversation(state, bot_id, chat["conversation_id"])
    return chat


def trim_messages(chat):
    if len(chat["messages"]) > MAX_MEMORY:
        chat["messages"] = chat["messages"][-MAX_MEMORY:]
    live = {msg.get("id") for msg in chat["messages"] if msg.get("id")}
    chat["pending"] = [mid for mid in chat["pending"] if mid in live]


def load_history(state, bot_id):
    directory = state.get("history_dir")
    if not directory:
        return []
    path = os.path.join(directory, bot_id + ".json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, UnicodeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data[-MAX_DISK:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        text = item.get("text")
        if role not in ("me", "bot", "error") or not isinstance(text, str) or not text:
            continue
        msg = {"role": role, "text": text[:MAX_TEXT]}
        if isinstance(item.get("id"), str):
            msg["id"] = item["id"]
        if isinstance(item.get("in_reply_to"), str):
            msg["in_reply_to"] = item["in_reply_to"]
        if item.get("status") == "queued":
            msg["status"] = "queued"
        out.append(msg)
    return out


def save_history(state, bot_id, messages):
    directory = state.get("history_dir")
    if not directory:
        return
    try:
        os.makedirs(directory, exist_ok=True)
        path = os.path.join(directory, bot_id + ".json")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(messages[-MAX_DISK:], fh)
        os.replace(tmp, path)
    except OSError:
        return


def post_json(url, payload, key, timeout=20):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read(1024)
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def _stamp():
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def audit_file(state):
    if state.get("audit_path"):
        return state["audit_path"]
    env = os.environ.get("GROK_BOTS_AUDIT")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".local", "share", "grok-bots", "audit.sqlite")


def _audit_lock(state):
    lock = state.get("audit_lock")
    if lock is None:
        lock = threading.Lock()
        state["audit_lock"] = lock
    return lock


def _audit_db(state):
    db = state.get("audit_db")
    if db is not None:
        return db
    path = audit_file(state)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path, timeout=5, check_same_thread=False)
    db.execute(
        "CREATE TABLE IF NOT EXISTS outbox ("
        "id INTEGER PRIMARY KEY, message_id TEXT UNIQUE, bot_id TEXT, "
        "conversation_id TEXT, text TEXT, reply_url TEXT, created TEXT, status TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS audit ("
        "id INTEGER PRIMARY KEY, ts TEXT, bot_id TEXT, message_id TEXT, "
        "kind TEXT, status TEXT, text TEXT)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS bot (bot_id TEXT PRIMARY KEY, conversation_id TEXT)"
    )
    db.commit()
    state["audit_db"] = db
    return db


def _audit_write(state, bot_id, message_id, kind, status, text):
    try:
        db = _audit_db(state)
        db.execute(
            "INSERT INTO audit (ts, bot_id, message_id, kind, status, text) VALUES (?,?,?,?,?,?)",
            (_stamp(), bot_id, message_id, kind, status, (text or "")[:MAX_TEXT]),
        )
        db.commit()
    except (OSError, sqlite3.Error):
        return


def remember_conversation(state, bot_id, conversation_id):
    try:
        db = _audit_db(state)
        db.execute(
            "INSERT INTO bot (bot_id, conversation_id) VALUES (?, ?) "
            "ON CONFLICT(bot_id) DO UPDATE SET conversation_id=excluded.conversation_id",
            (bot_id, conversation_id),
        )
        db.commit()
    except (OSError, sqlite3.Error):
        return


def stored_conversation(state, bot_id):
    try:
        row = _audit_db(state).execute(
            "SELECT conversation_id FROM bot WHERE bot_id=?", (bot_id,)
        ).fetchone()
    except (OSError, sqlite3.Error):
        return None
    if not row:
        return None
    return row[0]


def enqueue_outbox(state, bot_id, conversation_id, message_id, text, reply_url):
    db = _audit_db(state)
    db.execute(
        "INSERT OR REPLACE INTO outbox "
        "(message_id, bot_id, conversation_id, text, reply_url, created, status) "
        "VALUES (?,?,?,?,?,?, 'queued')",
        (message_id, bot_id, conversation_id, text, reply_url, _stamp()),
    )
    db.commit()
    _audit_write(state, bot_id, message_id, "prompt", "queued", text)


def drop_outbox(state, bot_id):
    try:
        db = _audit_db(state)
        db.execute("DELETE FROM outbox WHERE bot_id=? AND status='queued'", (bot_id,))
        db.commit()
    except (OSError, sqlite3.Error):
        return


def _queued_rows(state):
    return _audit_db(state).execute(
        "SELECT message_id, bot_id, conversation_id, text, reply_url "
        "FROM outbox WHERE status='queued' ORDER BY id"
    ).fetchall()


def _finish_row(state, message_id, status):
    _audit_db(state).execute(
        "UPDATE outbox SET status=? WHERE message_id=?", (status, message_id)
    )
    _audit_db(state).commit()


def _post(state, url, payload, key):
    fn = state.get("post")
    if fn is not None:
        return fn(url, payload, key)
    return post_json(url, payload, key)


def mark_message_sent(state, bot_id, message_id):
    chat = state["chats"].get(bot_id)
    if chat is None:
        messages = load_history(state, bot_id)
        changed = False
        for msg in messages:
            if msg.get("id") == message_id and msg.get("status") == "queued":
                msg.pop("status", None)
                changed = True
        if changed:
            save_history(state, bot_id, messages)
        return
    for msg in chat["messages"]:
        if msg.get("id") == message_id:
            msg.pop("status", None)
    if message_id not in chat["pending"]:
        chat["pending"].append(message_id)
    save_history(state, bot_id, chat["messages"])


def flush_outbox(state):
    lock = _audit_lock(state)
    with lock:
        try:
            rows = _queued_rows(state)
        except (OSError, sqlite3.Error):
            return
        bots = {safe_id(bot): bot for bot in state.get("bots") or []}
        for message_id, bot_id, conversation_id, text, reply_url in rows:
            bot = bots.get(bot_id)
            webhook = (bot.get("webhook") or "").strip() if bot else ""
            key = read_key(bot_id, state.get("keys_dir"))
            if not webhook or not key or not reply_url:
                return
            payload = {
                "conversation_id": conversation_id,
                "message_id": message_id,
                "text": text,
                "reply_url": reply_url,
            }
            try:
                status = _post(state, webhook, payload, key)
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                _audit_write(state, bot_id, message_id, "send", "offline", text)
                return
            if status < 200 or status >= 300:
                _finish_row(state, message_id, "failed")
                _audit_write(state, bot_id, message_id, "send", "http {}".format(status), text)
                state["inbox"].put((
                    "error", bot_id, message_id, "send failed: HTTP {}".format(status)
                ))
                continue
            _finish_row(state, message_id, "sent")
            _audit_write(state, bot_id, message_id, "send", "sent", text)
            state["inbox"].put(("sent", bot_id, message_id))


def kick_flush(state):
    if state.get("flushing"):
        return
    state["flushing"] = True

    def run():
        try:
            flush_outbox(state)
        finally:
            state["flushing"] = False

    threading.Thread(target=run, name="grok-flush", daemon=True).start()


def send_chat(state, bot, sync=False):
    chat = ensure_chat(state, bot)
    text = chat["input"].strip()
    if not text:
        return False
    bot_id = safe_id(bot)
    key = read_key(bot_id, state.get("keys_dir"))
    if not key:
        return False
    webhook = (bot.get("webhook") or "").strip()
    if not webhook:
        chat["messages"].append({"role": "error", "text": NO_WEBHOOK})
        trim_messages(chat)
        chat["scroll"] = 0
        save_history(state, bot_id, chat["messages"])
        return True
    if not state.get("reply_url"):
        chat["messages"].append({"role": "error", "text": NO_REPLY_HOST})
        trim_messages(chat)
        chat["scroll"] = 0
        save_history(state, bot_id, chat["messages"])
        return True
    message_id = str(uuid.uuid4())
    chat["messages"].append({"role": "me", "text": text, "id": message_id, "status": "queued"})
    trim_messages(chat)
    chat["input"] = ""
    chat["scroll"] = 0
    save_history(state, bot_id, chat["messages"])
    remember_conversation(state, bot_id, chat["conversation_id"])
    try:
        enqueue_outbox(state, bot_id, chat["conversation_id"], message_id, text, state["reply_url"])
    except (OSError, sqlite3.Error):
        chat["messages"][-1].pop("status", None)
        chat["pending"].append(message_id)
        save_history(state, bot_id, chat["messages"])
        return True
    if sync:
        flush_outbox(state)
        drain_inbox(state)
    else:
        kick_flush(state)
    return True


def apply_reply(state, conversation_id, in_reply_to, text):
    if not isinstance(text, str):
        return
    text = text.replace("\r\n", "\n").strip()
    if not text:
        return
    for bot in state["bots"]:
        bot_id = safe_id(bot)
        chat = state["chats"].get(bot_id)
        if not chat or chat["conversation_id"] != conversation_id:
            continue
        chat["messages"].append({
            "role": "bot",
            "text": text[:MAX_TEXT],
            "in_reply_to": in_reply_to or "",
        })
        if in_reply_to:
            chat["pending"] = [mid for mid in chat["pending"] if mid != in_reply_to]
        trim_messages(chat)
        chat["scroll"] = 0
        save_history(state, bot_id, chat["messages"])
        _audit_write(state, bot_id, in_reply_to or "", "reply", "received", text)
        return


def apply_error(state, bot_id, message_id, text):
    chat = state["chats"].get(bot_id)
    if not chat:
        return
    for msg in chat["messages"]:
        if msg.get("id") == message_id:
            msg.pop("status", None)
    chat["messages"].append({"role": "error", "text": text})
    chat["pending"] = [mid for mid in chat["pending"] if mid != message_id]
    trim_messages(chat)
    chat["scroll"] = 0
    save_history(state, bot_id, chat["messages"])


def drain_inbox(state):
    changed = False
    while True:
        try:
            item = state["inbox"].get_nowait()
        except queue.Empty:
            break
        changed = True
        if item[0] == "reply":
            apply_reply(state, item[1], item[2], item[3])
        elif item[0] == "error":
            apply_error(state, item[1], item[2], item[3])
        elif item[0] == "sent":
            mark_message_sent(state, item[1], item[2])
        elif item[0] == "voice":
            chat = state["chats"].get(item[1])
            if chat is None:
                state["voice_status"] = None
            else:
                placed = apply_voice_text(chat, item[2])
                if placed == "full":
                    state["voice_status"] = VOICE_FULL
                elif state.get("voice_slow"):
                    state["voice_status"] = VOICE_SLOW
                else:
                    state["voice_status"] = None
        elif item[0] == "voice_error":
            state["voice_status"] = item[1]
    return changed


def reply_source_allowed(addr):
    if not isinstance(addr, str) or not addr:
        return False
    text = addr.split("%", 1)[0]
    if text.startswith("::ffff:"):
        text = text[7:]
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    if ip.version == 4 and ip in TAILSCALE_V4:
        return True
    if ip.version == 6 and ip in TAILSCALE_V6:
        return True
    return False


class ReplyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        return

    def handle_error(self, request, client_address):
        return

    def __getattr__(self, name):
        if name.startswith("do_"):
            return self._route
        raise AttributeError(name)

    def do_POST(self):
        self._route()

    def _route(self):
        source = self.client_address[0] if self.client_address else ""
        if not reply_source_allowed(source):
            self._send(403, b"forbidden")
            return
        path = self.path.split("?", 1)[0]
        if path != "/reply":
            self._send(404, b"not found")
            return
        if self.command != "POST":
            self._send(405, b"method")
            return
        self._read_reply()

    def _read_reply(self):
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            raw = self.rfile.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                self._send(413, b"too big")
                return
        else:
            try:
                length = int(length_header)
            except ValueError:
                self._send(400, b"bad length")
                return
            if length < 0 or length > MAX_BODY:
                self._send(413, b"too big")
                return
            raw = self.rfile.read(length) if length else b""
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            self._send(400, b"bad json")
            return
        if not isinstance(data, dict):
            self._send(400, b"bad json")
            return
        text = data.get("text")
        conv = data.get("conversation_id")
        reply_to = data.get("in_reply_to", "")
        if not isinstance(text, str) or not isinstance(conv, str):
            self._send(400, b"bad json")
            return
        if not isinstance(reply_to, str):
            reply_to = ""
        self.server.state["inbox"].put(("reply", conv, reply_to, text))
        self._send(200, b"")

    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        if code == 405:
            self.send_header("Allow", "POST")
        self.end_headers()
        self.wfile.write(body)


class ReplyServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, state):
        self.state = state
        super().__init__(addr, ReplyHandler)

    def server_bind(self):
        if self.address_family == socket.AF_INET6:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        super().server_bind()


class ReplyListener:
    # bots.json, the reply URL, and the desktop Exec do not choose this.
    # The wildcard is passed to bind() so it cannot follow a localhost default.
    def __init__(self, servers):
        self.servers = servers
        self.server_address = servers[0].server_address
        self.socket = servers[0].socket


def _serve(server, ready):
    ready.set()
    server.serve_forever(poll_interval=0.2)


def _bind_one(state, family, addr):
    class Bound(ReplyServer):
        address_family = family

    server = Bound(addr, state)
    got = server.socket.getsockname()[0]
    if family == socket.AF_INET and addr[0] == "0.0.0.0" and got != "0.0.0.0":
        server.server_close()
        raise OSError("reply socket bound to {} instead of 0.0.0.0".format(got))
    ready = threading.Event()
    thread = threading.Thread(target=_serve, args=(server, ready), name="grok-reply", daemon=True)
    thread.start()
    ready.wait(timeout=2)
    server.thread = thread
    return server


def start_reply_server(state, host=None, port=REPLY_PORT):
    if not host:
        host = REPLY_HOST
    v4 = _bind_one(state, socket.AF_INET, (host, port))
    servers = [v4]
    if host == REPLY_HOST:
        try:
            servers.append(_bind_one(state, socket.AF_INET6, ("::", v4.server_address[1])))
        except OSError:
            pass
    return ReplyListener(servers)


def stop_server(server):
    if server is None:
        return
    servers = getattr(server, "servers", None) or [server]
    for item in servers:
        thread = getattr(item, "thread", None)
        if thread is not None and thread.is_alive():
            item.shutdown()
            thread.join(timeout=2)
        item.server_close()


def encode_png(width, height, rgb):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def write_png(path, surf):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(surf.png())


def draw_icon(size=256):
    surf = Surface(size, size)
    surf.fill(0, 0, size, size, ICON_BG)
    margin = size // 5
    surf.fill(margin, margin, size - 2 * margin, size - 2 * margin, CARD)
    pad = margin + size // 10
    bar_w = size - 2 * pad
    bar_h = max(8, size // 12)
    gap = size // 10
    y = margin + size // 8
    for color in (AMBER, BAR, BAR):
        surf.fill(pad, y, bar_w, bar_h, color)
        y += bar_h + gap
    return surf


def pack_pixel(r, g, b, channels, bpp):
    value = 0
    for component, (offset, length) in zip((r, g, b), channels):
        if length <= 0:
            continue
        value |= (component >> (8 - length)) << offset
    return value.to_bytes(bpp // 8, "little")


def blit_rgb(target, rgb, info):
    width = min(SCREEN_W, info["xres"])
    height = min(SCREEN_H, info["yres"])
    x0 = info["xoffset"] + max(0, (info["xres"] - SCREEN_W) // 2)
    y0 = info["yoffset"] + max(0, (info["yres"] - SCREEN_H) // 2)
    channels = info["channels"]
    bpp = info["bpp"]
    pixel_bytes = bpp // 8
    line = info["line_length"]
    limit = info["smem_len"]
    row = bytearray(width * pixel_bytes)
    for y in range(height):
        src = y * SCREEN_W * 3
        pos = 0
        for x in range(width):
            i = src + x * 3
            packed = pack_pixel(rgb[i], rgb[i + 1], rgb[i + 2], channels, bpp)
            row[pos:pos + pixel_bytes] = packed
            pos += pixel_bytes
        dest = (y0 + y) * line + x0 * pixel_bytes
        if dest < 0 or dest + pos > limit:
            raise OSError("framebuffer stride does not fit the screen")
        target.seek(dest)
        target.write(row)


def _ioctl_const(direction, number, size):
    return (direction << 30) | (size << 16) | (ord("E") << 8) | number


EVIOCGNAME = _ioctl_const(2, 0x06, 256)
EVIOCGBIT_KEY = _ioctl_const(2, 0x21, 96)
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602


def read_fb_info(fd):
    import fcntl

    var = bytearray(160)
    fcntl.ioctl(fd, FBIOGET_VSCREENINFO, var)
    xres, yres, _xvirt, yvirt, xoffset, yoffset, bpp, _gray = struct.unpack_from("<8I", var)
    red = struct.unpack_from("<3I", var, 32)
    green = struct.unpack_from("<3I", var, 44)
    blue = struct.unpack_from("<3I", var, 56)
    fix = bytearray(80)
    fcntl.ioctl(fd, FBIOGET_FSCREENINFO, fix)
    if struct.calcsize("L") == 8:
        smem_len = struct.unpack_from("<I", fix, 24)[0]
        line_length = struct.unpack_from("<I", fix, 48)[0]
    else:
        smem_len = struct.unpack_from("<I", fix, 20)[0]
        line_length = struct.unpack_from("<I", fix, 44)[0]
    if bpp not in (16, 32) or line_length <= 0:
        raise OSError("unsupported framebuffer {} bpp".format(bpp))
    if smem_len <= 0:
        smem_len = line_length * max(yres, yvirt)
    return {
        "xres": xres,
        "yres": yres,
        "xoffset": xoffset,
        "yoffset": yoffset,
        "bpp": bpp,
        "channels": ((red[0], red[1]), (green[0], green[1]), (blue[0], blue[1])),
        "line_length": line_length,
        "smem_len": smem_len,
    }


class MemoryTarget:
    def __init__(self, size):
        self.buf = bytearray(size)
        self.pos = 0

    def seek(self, pos):
        self.pos = pos

    def write(self, data):
        end = self.pos + len(data)
        self.buf[self.pos:end] = data
        self.pos = end


def open_framebuffer():
    import fcntl
    import mmap

    path = os.environ.get("APPLAUNCH_LINUX_FBDEV_DEVICE", "/dev/fb0")
    fd = os.open(path, os.O_RDWR)
    try:
        info = read_fb_info(fd)
        mm = mmap.mmap(fd, info["smem_len"], mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE)
    except Exception:
        os.close(fd)
        raise
    info["fd"] = fd
    info["mm"] = mm
    info["path"] = path
    return info


def close_framebuffer(info):
    if not info:
        return
    mm = info.get("mm")
    if mm is not None:
        mm.close()
    fd = info.get("fd")
    if fd is not None:
        os.close(fd)


def blank_framebuffer(info):
    mm = info.get("mm")
    if mm is None:
        return
    mm.seek(0)
    mm.write(b"\x00" * info["smem_len"])


# PYG10_BL_PWM, exposed by the kernel backlight class. max_brightness is 100.
BACKLIGHT_PATH = "/sys/class/backlight/backlight"
IDLE_DIM_SEC = 60
IDLE_OFF_SEC = 120
PHASE_ON = "on"
PHASE_DIM = "dim"
PHASE_OFF = "off"


def dim_level(saved):
    if saved <= 1:
        return saved
    level = saved // 5
    if level < 1:
        level = 1
    return level


def _idle_seconds(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be a number of seconds")
    if value < 0:
        raise ValueError(name + " must be >= 0")
    try:
        return int(value)
    except (OverflowError, ValueError):
        raise ValueError(name + " must be a number of seconds")


def parse_idle(data):
    if "idle" in data and data["idle"] not in (True, False):
        raise ValueError("idle must be true or false")
    if data.get("idle") is False:
        return 0, 0
    dim = data["idle_dim"] if "idle_dim" in data else IDLE_DIM_SEC
    off = data["idle_off"] if "idle_off" in data else IDLE_OFF_SEC
    return _idle_seconds(dim, "idle_dim"), _idle_seconds(off, "idle_off")


class Backlight:
    def __init__(self, path):
        self.path = path
        self.saved = None
        self.max_brightness = 100
        self.ok = False

    def _file(self, name):
        return os.path.join(self.path, name)

    def read_int(self, name):
        with open(self._file(name), encoding="utf-8") as fh:
            return int(fh.read().strip())

    def write_brightness(self, value):
        value = int(value)
        if value < 0:
            value = 0
        if value > self.max_brightness:
            value = self.max_brightness
        fd = os.open(self._file("brightness"), os.O_WRONLY | os.O_TRUNC)
        try:
            os.write(fd, str(value).encode("ascii"))
        finally:
            os.close(fd)
        return value

    def open(self):
        try:
            try:
                self.max_brightness = self.read_int("max_brightness")
            except (OSError, ValueError):
                self.max_brightness = 100
            if self.max_brightness < 1:
                self.max_brightness = 100
            current = self.read_int("brightness")
        except (OSError, ValueError):
            return False
        if current < 0:
            current = 0
        if current > self.max_brightness:
            current = self.max_brightness
        try:
            self.write_brightness(current)
        except OSError:
            return False
        self.saved = current
        self.ok = True
        return True

    def apply(self, phase):
        if not self.ok or self.saved is None:
            return False
        if phase == PHASE_OFF:
            level = 0
        elif phase == PHASE_DIM:
            level = dim_level(self.saved)
        else:
            level = self.saved
        try:
            self.write_brightness(level)
        except OSError:
            self.ok = False
            return False
        return True

    def restore(self):
        if self.saved is None:
            return
        try:
            self.write_brightness(self.saved)
        except OSError:
            self.ok = False


class IdlePower:
    """Dim the backlight, then turn it off. The key that wakes the screen is swallowed."""

    def __init__(self, dim_after, off_after, backlight, blank, now):
        self.dim_after = dim_after if dim_after and dim_after > 0 else 0
        self.off_after = off_after if off_after and off_after > 0 else 0
        if self.off_after and self.dim_after >= self.off_after:
            self.dim_after = 0
        self.backlight = backlight if backlight is not None and backlight.ok else None
        self.blank = blank
        self.phase = PHASE_ON
        self.last = now
        self.swallow = None
        self.blanked = False
        self.redraw = False
        self.enabled = bool(self.dim_after or self.off_after)

    def restore(self):
        self.phase = PHASE_ON
        self.swallow = None
        self.blanked = False
        self.redraw = False
        if self.backlight is not None:
            self.backlight.restore()

    def _target(self, now):
        if not self.enabled:
            return PHASE_ON
        idle_for = now - self.last
        if self.off_after and idle_for >= self.off_after:
            return PHASE_OFF
        if self.dim_after and idle_for >= self.dim_after:
            return PHASE_DIM
        return PHASE_ON

    def _enter(self, phase):
        if phase == self.phase:
            return
        self.phase = phase
        if self.backlight is not None:
            if self.backlight.apply(phase):
                return
            self.backlight = None
        if phase == PHASE_OFF and self.blank is not None:
            self.blank()
            self.blanked = True

    def poll(self, now):
        self._enter(self._target(now))

    def wake(self, now):
        """Reset the idle clock. Restore the screen when it was dim or off.

        Returns True when the framebuffer was blanked and must be drawn again.
        """
        self.last = now
        if not self.enabled or self.phase == PHASE_ON:
            return False
        redraw = self.blanked and self.backlight is None
        self.phase = PHASE_ON
        self.swallow = None
        self.blanked = False
        if self.backlight is not None and not self.backlight.apply(PHASE_ON):
            self.backlight = None
            redraw = True
        self.redraw = redraw
        return redraw

    def on_key(self, code, value, now):
        """Return True when this event must not reach the UI."""
        if not self.enabled:
            return False
        if self.swallow is not None and code == self.swallow:
            if value == 0:
                self.swallow = None
            self.last = now
            return True
        if self.phase != PHASE_ON:
            self.wake(now)
            if value != 0:
                self.swallow = code
            return True
        self.last = now
        return False

    def consume_redraw(self):
        flag = self.redraw
        self.redraw = False
        return flag

    def timeout(self, now):
        cap = 0.25
        if not self.enabled or self.phase == PHASE_OFF:
            return cap
        idle_for = now - self.last
        waits = []
        if self.phase == PHASE_ON and self.dim_after:
            waits.append(self.dim_after - idle_for)
        if self.off_after:
            waits.append(self.off_after - idle_for)
        if not waits:
            return cap
        nxt = min(waits)
        if nxt < 0:
            return 0
        if nxt > cap:
            return cap
        return nxt


def handle_idle_key(idle, shifts, code, value, now):
    if idle.on_key(code, value, now):
        if code in SHIFT_KEYS and value == 0:
            shifts.discard(code)
        return True, idle.consume_redraw()
    return False, False


def request_stop(state, power):
    if power is not None:
        power.restore()
    state["quit"] = True


def open_backlight(path=None):
    path = path or BACKLIGHT_PATH
    light = Backlight(path)
    if light.open():
        return light
    print(
        "grok-bots: backlight {} is not writable; blanking the framebuffer when idle".format(path),
        file=sys.stderr,
    )
    return None


def _device_name(fd):
    import fcntl

    buf = bytearray(256)
    fcntl.ioctl(fd, EVIOCGNAME, buf)
    return buf.split(b"\x00", 1)[0].decode("utf-8", "replace")


def _has_key(fd, code):
    import fcntl

    buf = bytearray(96)
    fcntl.ioctl(fd, EVIOCGBIT_KEY, buf)
    return bool(buf[code // 8] & (1 << (code % 8)))


def _keyboard_score(fd, path):
    try:
        name = _device_name(fd).lower()
    except OSError:
        name = ""
    if not (_has_key(fd, KEY_ESC) and _has_key(fd, KEY_ENTER)):
        return -1, name
    score = 1
    if "cardputer" in name or "tca8418" in name or path.endswith("cardputer-zero-internal"):
        score += 100
    if _has_key(fd, KEY_F) and _has_key(fd, KEY_X):
        score += 5
    return score, name


def open_keyboard():
    forced = os.environ.get("GROK_BOTS_INPUT")
    if forced:
        paths = [forced]
    else:
        paths = []
        preferred = "/dev/input/cardputer-zero-internal"
        if os.path.exists(preferred):
            paths.append(preferred)
        try:
            names = sorted(os.listdir("/dev/input"))
        except OSError:
            names = []
        for name in names:
            if name.startswith("event"):
                paths.append(os.path.join("/dev/input", name))
    best = None
    for path in paths:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except OSError:
            continue
        try:
            score, _name = _keyboard_score(fd, path)
        except OSError:
            os.close(fd)
            continue
        if score < 0:
            os.close(fd)
            continue
        if best is None or score > best[0]:
            if best is not None:
                os.close(best[1])
            best = (score, fd, path)
        else:
            os.close(fd)
    if best is None:
        raise OSError("no keyboard with ESC and Enter")
    return {"fd": best[1], "path": best[2]}


def close_keyboard(kb):
    if kb:
        os.close(kb["fd"])


ESC_HOLD_SEC = 0.7


def apply_esc(state, held):
    if state.get("screen") == "chat":
        shutdown_voice(state)
    if held >= ESC_HOLD_SEC:
        state["quit"] = True
        return True
    return on_key(state, KEY_ESC)


def read_key_events(fd, pending):
    try:
        data = os.read(fd, 24 * 32)
    except BlockingIOError:
        return []
    if not data:
        return []
    pending.extend(data)
    events = []
    while len(pending) >= 24:
        sec, usec, ev_type, code, value = struct.unpack_from("<qqHHi", pending)
        del pending[:24]
        if ev_type == 1:
            events.append((code, value, sec + usec / 1_000_000))
    return events


def present(info, surf):
    blit_rgb(info["mm"], surf.buf, info)


def show_message(info, text):
    state = new_state([], text)
    present(info, render(state))


def run_device(state):
    import select
    import signal
    import time

    holder = [None]

    def stop(_signum, _frame):
        request_stop(state, holder[0])

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    info = None
    kb = None
    server = None
    try:
        info = open_framebuffer()
        try:
            kb = open_keyboard()
        except OSError as exc:
            show_message(info, "Keyboard: {}.\nAdd this user to the input group, then log in again.".format(exc))
            time.sleep(5)
            return 1
        try:
            server = start_reply_server(state)
        except OSError:
            state["server_error"] = "port {} busy".format(REPLY_PORT)
        dim_after = state.get("idle_dim") or 0
        off_after = state.get("idle_off") or 0
        backlight = open_backlight() if dim_after or off_after else None

        def blank():
            try:
                blank_framebuffer(info)
            except OSError:
                pass

        idle = IdlePower(dim_after, off_after, backlight, blank, time.monotonic())
        holder[0] = idle
        now = time.monotonic()
        poll_status(state, now)
        present(info, render(state))
        pending = bytearray()
        esc_down = None
        shifts = set()
        ctrls = set()
        while not state["quit"]:
            now = time.monotonic()
            try:
                ready, _, _ = select.select([kb["fd"]], [], [], idle.timeout(now))
            except InterruptedError:
                continue
            if state["quit"]:
                break
            now = time.monotonic()
            idle.poll(now)
            changed = poll_status(state, now)
            if state.get("voice_status") == SPEAKING and not speech_alive(state):
                state["voice_status"] = None
                changed = True
            if now - state.get("flush_at", 0) >= 5:
                state["flush_at"] = now
                kick_flush(state)
            if drain_inbox(state):
                idle.wake(now)
                changed = True
            if ready:
                for code, value, when in read_key_events(kb["fd"], pending):
                    if state["quit"]:
                        break
                    swallowed, redraw = handle_idle_key(idle, shifts, code, value, now)
                    if swallowed:
                        if value == 0 and code in CTRL_KEYS:
                            ctrls.discard(code)
                        changed = redraw or changed
                        continue
                    if code in CTRL_KEYS:
                        if value == 0:
                            ctrls.discard(code)
                        else:
                            ctrls.add(code)
                        continue
                    if code in SHIFT_KEYS:
                        if value == 0:
                            shifts.discard(code)
                        else:
                            shifts.add(code)
                        continue
                    if code == KEY_ESC:
                        if value == 1:
                            esc_down = when
                        elif value == 0 and esc_down is not None:
                            changed = apply_esc(state, when - esc_down) or changed
                            esc_down = None
                        elif value == 2 and esc_down is not None and when - esc_down >= ESC_HOLD_SEC:
                            state["quit"] = True
                        continue
                    if value == 1 and speech_alive(state):
                        stop_speech(state)
                        changed = True
                        continue
                    if code == KEY_TAB:
                        changed = on_voice_event(state, value) or changed
                        continue
                    if value in (1, 2):
                        changed = on_key(state, code, bool(shifts), value == 2, bool(ctrls)) or changed
            if changed and not state["quit"]:
                present(info, render(state))
        return 0
    finally:
        stop_speech(state)
        shutdown_voice(state)
        job = state.get("voice_job")
        if job is not None:
            job.join(timeout=1)
        if holder[0] is not None:
            holder[0].restore()
        stop_server(server)
        if info is not None:
            try:
                blank_framebuffer(info)
            except OSError:
                pass
            close_framebuffer(info)
        close_keyboard(kb)


def _demo_status(state):
    state["battery"] = {"percent": 76, "charging": True}
    state["wifi"] = {"connected": True, "bars": 3, "percent": 62}


def _shot_state(name):
    bot = {
        "id": "assistant",
        "name": name,
        "webhook": "https://example.invalid/hook",
    }
    state = new_state([bot])
    state["screen"] = "chat"
    state["assume_key"] = True
    state["history_dir"] = None
    state["reply_url"] = "http://device.example.ts.net:{}/reply".format(REPLY_PORT)
    return state, bot


def dump_screenshots(directory, state):
    os.makedirs(directory, exist_ok=True)
    _demo_status(state)
    picker = render(state)
    write_png(os.path.join(directory, "picker.png"), picker)
    label = state["bots"][0]["name"] if state["bots"] else "Assistant"
    chat_state, bot = _shot_state(label)
    _demo_status(chat_state)
    chat = ensure_chat(chat_state, bot)
    chat["messages"] = [
        {"role": "me", "text": "Hello", "id": "1"},
        {"role": "bot", "text": "Hi. What should I do next?", "in_reply_to": "1"},
        {"role": "me", "text": "Status, please.", "id": "2"},
        {"role": "bot", "text": "All quiet.", "in_reply_to": "2"},
    ]
    chat["pending"] = []
    chat["input"] = ""
    write_png(os.path.join(directory, "chat.png"), render(chat_state))

    waiting_state, waiting_bot = _shot_state(label)
    waiting = ensure_chat(waiting_state, waiting_bot)
    waiting["messages"] = [{"role": "me", "text": "Hello", "id": "1"}]
    waiting["pending"] = ["1"]
    waiting["input"] = ""
    _demo_status(waiting_state)
    write_png(os.path.join(directory, "waiting.png"), render(waiting_state))

    clear_state, clear_bot = _shot_state(label)
    _demo_status(clear_state)
    clearing = ensure_chat(clear_state, clear_bot)
    clearing["messages"] = list(chat["messages"])
    clearing["pending"] = []
    clearing["input"] = ""
    clearing["confirm_clear"] = True
    write_png(os.path.join(directory, "clear.png"), render(clear_state))
    return picker


def _status(url, data=None, method="GET"):
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


def _assert_store():
    root = os.path.dirname(HERE)
    manifest = json.load(open(os.path.join(root, "app-builder.json"), encoding="utf-8"))
    assert manifest["version"] == "0.3.4-1"
    store = manifest["store"]
    assert len(store["summary"].strip()) <= 80
    assert store["license"] == "MIT"
    assert store["categories"] == ["AI"]
    assert store["share_code"] == "GRKC"
    assert store["author"] == {"github": "", "display_name": "pickcurious"}
    assert store.get("source_repo") == "https://github.com/Pickcurious/cardputerzero-grok-chat"
    assert store["screenshots"] == [
        "screenshots/picker.png",
        "screenshots/chat.png",
        "screenshots/waiting.png",
    ]
    perms = store["permissions"]
    assert set(perms) == {
        "camera", "microphone", "imu", "network",
        "additional_hardware", "background_service", "external_display",
    }
    assert perms["network"] is True
    assert perms["microphone"] is True
    assert perms["background_service"] is False
    assert all(
        value is False for key, value in perms.items() if key not in ("network", "microphone")
    )


def _assert_public_tree():
    root = os.path.dirname(HERE)
    banned = (
        "api2." + "cursor.sh",
        "tail" + "9b82a6",
        "patrick" + "danton",
        "viper" + "26007",
        "automations/" + "webhook",
    )
    skip_dirs = {".git", "dist", "__pycache__", "assets", "screenshots"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in skip_dirs]
        for name in filenames:
            if not name.endswith((".py", ".md", ".json", ".yml", ".yaml", ".sh", ".txt")):
                continue
            path = os.path.join(dirpath, name)
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            if name == "app-builder.json":
                allowed = "https://github.com/Pickcurious/cardputerzero-grok-chat"
                if text.count(allowed) != 1:
                    raise AssertionError("source_repo must appear once")
                text = text.replace(allowed, "", 1)
            for item in banned:
                if item in text:
                    raise AssertionError("{} contains {}".format(path, item))


def self_test():
    import ast
    import tempfile

    bots = load_bots(DEFAULT_CONFIG)
    assert [bot["name"] for bot in bots] == ["Chief of staff"]
    assert bots[0]["webhook"] == ""
    assert bots[0]["id"] == "chief-of-staff"
    _assert_public_tree()
    _assert_store()
    raw_config = open(DEFAULT_CONFIG, encoding="utf-8").read().lower()
    assert "bearer" not in raw_config
    with open(__file__, encoding="utf-8") as fh:
        source = fh.read()
    modules = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module.split(".")[0])
    allowed = {
        "json", "os", "struct", "sys", "zlib", "font", "fcntl", "mmap",
        "select", "signal", "time", "ast", "tempfile", "queue", "threading",
        "uuid", "urllib", "http", "ipaddress", "socket", "subprocess", "io",
        "importlib", "wave", "sqlite3",
    }
    extra = set(modules) - allowed
    assert not extra, extra
    needed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 ")
    needed.update("!@#$%^&*()_+-=[]{}|;:'\",.<>/?`~\\")
    missing = [ch for ch in needed if ord(ch) not in font.SMALL["glyphs"]]
    assert not missing, missing
    assert safe_id(bots[0]) == "chief-of-staff"
    assert safe_id({"id": "../x", "name": "n"}) == "x"
    assert safe_id({"name": "Two"}) == "two"
    assert missing_key_text("chief-of-staff") == (
        "no key: put it in ~/.config/grok-bots/keys/chief-of-staff"
    )
    assert REPLY_PORT == 47615
    assert REPLY_HOST == "0.0.0.0"
    sample = json.dumps({"Self": {"DNSName": "cardputer.example.ts.net.", "HostName": "cardputer"}})
    assert dns_from_tailscale_status(sample) == "cardputer.example.ts.net"
    assert dns_from_tailscale_status("{}") is None
    assert dns_from_tailscale_status("not-json") is None

    def _boom():
        raise OSError("tailscale missing")

    assert detect_reply_host(run=lambda: sample) == "cardputer.example.ts.net"
    assert detect_reply_host(run=_boom) is None
    assert detect_reply_host(run=lambda: "not-json") is None
    detected = "cardputer.example.ts.net"
    assert resolve_reply_url(
        "http://override.example:47615/reply", detected
    ) == "http://override.example:47615/reply"
    assert resolve_reply_url(" override.example.ts.net. ", detected) == (
        "http://override.example.ts.net:{}/reply".format(REPLY_PORT)
    )
    assert resolve_reply_url("", detected) == "http://{}:{}/reply".format(detected, REPLY_PORT)
    assert resolve_reply_url(None, None) is None
    assert resolve_reply_url("ftp://override.example/reply", detected) is None
    notice = new_state(bots)
    notice["screen"] = "chat"
    notice["reply_url"] = "http://device.example.ts.net:47615/reply"
    assert chat_notice(notice, bots[0]) == NO_WEBHOOK
    hooked = dict(bots[0])
    hooked["webhook"] = "https://example.invalid/hook"
    missing_host = new_state([hooked])
    missing_host["screen"] = "chat"
    assert chat_notice(missing_host, hooked) == NO_REPLY_HOST
    assert text_width(CHAT_HINT, font.SMALL) < SCREEN_W - 8
    assert key_char(KEY_F, False) == "f"
    assert key_char(KEY_F, True) == "F"
    assert key_char(26, False) == "!"
    assert key_char(KEY_SPACE, False) == " "
    assert key_char(KEY_UP, False) is None

    with tempfile.TemporaryDirectory() as tmp:
        os.environ["GROK_BOTS_KEYS"] = os.path.join(tmp, "keys")
        os.environ["GROK_BOTS_HISTORY"] = os.path.join(tmp, "history")
        os.environ["GROK_BOTS_AUDIT"] = os.path.join(tmp, "audit.sqlite")
        _test_ui_and_network(bots, tmp)

    print("self-test ok")
    return 0


def _test_ui_and_network(bots, tmp):
    state = new_state(bots)
    home = render(state)
    assert (home.w, home.h) == (SCREEN_W, SCREEN_H)
    assert len(home.buf) == SCREEN_W * SCREEN_H * 3
    assert _pixel(home, 1, HEADER_H + 4) == AMBER
    footer = text_width("F/X select    OK open    ESC back", font.SMALL)
    assert footer < SCREEN_W - 8

    assert on_key(state, KEY_ENTER)
    assert state["screen"] == "chat"
    chat_surf = render(state)
    assert chat_surf.buf != home.buf
    assert any(_pixel(chat_surf, x, HEADER_H + 14) != BG for x in range(8, 120))
    assert apply_esc(state, 0.1)
    assert state["screen"] == "list" and not state["quit"]
    assert apply_esc(state, 0.8)
    assert state["quit"]

    many = [
        {"name": "One", "webhook": ""},
        {"name": "Two", "webhook": "https://example.invalid/hook", "note": "kept"},
        {"name": "Three", "webhook": ""},
        {"name": "Four", "webhook": ""},
        {"name": "Five", "webhook": ""},
    ]
    state = new_state(many)
    on_key(state, KEY_X)
    assert state["index"] == 1
    on_key(state, KEY_DOWN)
    assert state["index"] == 2
    on_key(state, KEY_F)
    assert state["index"] == 1
    on_key(state, KEY_Z)
    assert state["index"] == 0
    on_key(state, KEY_C)
    assert state["index"] == 1
    on_key(state, KEY_UP)
    assert state["index"] == 0
    on_key(state, KEY_RIGHT)
    assert state["index"] == 1
    assert many[1]["note"] == "kept"
    on_key(state, KEY_ENTER)
    assert state["screen"] == "chat"
    opened = render(state)
    assert any(_pixel(opened, x, HEADER_H + 14) != BG for x in range(8, 120))

    info = {
        "xres": 320,
        "yres": 170,
        "xoffset": 0,
        "yoffset": 0,
        "bpp": 16,
        "channels": ((11, 5), (5, 6), (0, 5)),
        "line_length": 640,
        "smem_len": 640 * 170,
    }
    red = bytearray([255, 0, 0]) * (SCREEN_W * SCREEN_H)
    target = MemoryTarget(info["smem_len"])
    blit_rgb(target, red, info)
    assert target.buf[0:2] == b"\x00\xf8"

    png = home.png()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", png[16:24])
    assert (width, height) == (SCREEN_W, SCREEN_H)

    icon = draw_icon()
    assert (icon.w, icon.h) == (256, 256)

    try:
        load_bots(os.path.join(HERE, "font.py"))
    except ValueError:
        pass
    else:
        raise AssertionError("font.py should not parse as bot config")

    cfg = os.path.join(tmp, "bots.json")
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({
            "reply_url": "http://file.test/reply",
            "bots": [{"name": "N", "webhook": ""}],
        }, fh)
    loaded, file_reply, idle = load_config(cfg)
    assert loaded[0]["name"] == "N"
    assert file_reply == "http://file.test/reply"
    assert idle == (IDLE_DIM_SEC, IDLE_OFF_SEC)

    shots = os.path.join(tmp, "shots")
    dump_screenshots(shots, new_state(bots))
    for name in ("picker.png", "chat.png", "waiting.png"):
        data = open(os.path.join(shots, name), "rb").read()
        assert data.startswith(b"\x89PNG\r\n\x1a\n")
        w, h = struct.unpack(">II", data[16:24])
        assert (w, h) == (SCREEN_W, SCREEN_H)
    assert open(os.path.join(shots, "chat.png"), "rb").read() != open(os.path.join(shots, "waiting.png"), "rb").read()
    assert open(os.path.join(shots, "picker.png"), "rb").read() != open(os.path.join(shots, "chat.png"), "rb").read()

    _test_typing(bots)
    _test_voice(bots)
    _test_history_cap()
    _test_bind_and_source()
    _test_reply_server()
    _test_webhook(tmp)
    _test_idle(tmp)
    _test_status_and_clear(tmp)
    _test_outbox(tmp)
    _test_speak(tmp)


def _voice_chat(bots):
    bot = dict(bots[0])
    bot["webhook"] = "https://example.invalid/hook"
    state = new_state([bot])
    state["assume_key"] = True
    state["reply_url"] = "http://device.example.ts.net:47615/reply"
    state["screen"] = "chat"
    state["history_dir"] = None
    state["sync_send"] = True
    return state, bot


def _test_voice(bots):
    import tempfile
    import time

    for note in VOICE_NOTES:
        assert text_width(note, font.SMALL) < SCREEN_W - 8, note
    assert key_char(KEY_TAB, False) is None
    assert KEY_TAB not in LETTERS

    cards = (
        " 0 [Headphones    ]: usb - Headset\n"
        " 1 [ES8389Audio    ]: cardputerzero-a - ES8389-Audio\n"
        "                      ES8389-Audio\n"
    )
    pcm = (
        "00-00: Headset :  : playback 1 : capture 1\n"
        "01-00: ES8389 HiFi ES8389 HiFi-0 :  : playback 1 : capture 1\n"
        "01-01: ES8389 unused :  : playback 1 : capture 0\n"
    )
    assert parse_capture_cards(pcm) == [0, 1]
    assert choose_capture_card(parse_alsa_cards(cards), parse_capture_cards(pcm)) == "ES8389Audio"
    assert alsa_plug("ES8389Audio") == "plughw:CARD=ES8389Audio,DEV=0"
    assert parse_capture_cards("00-00: silent : playback 1 : capture 0\n") == []
    argv = arecord_argv("default", "/tmp/grok-voice.wav", 15)
    assert argv == [
        "arecord", "-q", "-D", "default",
        "-f", "S16_LE", "-r", "16000", "-c", "1",
        "-t", "wav", "-d", "15",
        "/tmp/grok-voice.wav",
    ]
    assert capture_device("/no/such/cards", "/no/such/pcm") is None
    with tempfile.TemporaryDirectory() as tmp:
        assert venv_site_packages(os.path.join(tmp, "missing")) is None
        site = os.path.join(tmp, "lib", "python3.13", "site-packages")
        os.makedirs(site)
        assert venv_site_packages(os.path.join(tmp, "lib")) == site

    with tempfile.TemporaryDirectory() as tmp:
        assert resolve_model_dir(tmp) is None
        nested = os.path.join(tmp, "vosk-model-small-en-us-0.15", "conf")
        os.makedirs(nested)
        with open(os.path.join(nested, "model.conf"), "w", encoding="utf-8") as fh:
            fh.write("beam=10\n")
        found = resolve_model_dir(tmp)
        assert found.endswith("vosk-model-small-en-us-0.15")
        assert is_vosk_model(found)
        assert resolve_model_dir(found) == found

    plenty = "MemAvailable: 400000 kB\nSwapFree: 0 kB\n"
    tight = "MemAvailable: 1000 kB\nSwapFree: 8000000 kB\n"
    # CardputerZero test: about 107 MB free and several GB of swap.
    patrick = "MemAvailable: 109568 kB\nSwapFree: 4613734 kB\n"
    assert mem_available_kb(plenty) == 400000
    assert meminfo_kb(patrick, "SwapFree:") == 4613734
    assert memory_budget(plenty) == "ok"
    assert not memory_too_low(plenty)
    assert not memory_slow(plenty)
    assert memory_budget(tight) == "refuse"
    assert memory_too_low(tight)
    assert memory_budget(patrick) == "slow"
    assert not memory_too_low(patrick)
    assert memory_slow(patrick)
    assert memory_budget("MemAvailable: 100000 kB\n") == "refuse"
    assert memory_budget("MemAvailable: 100000 kB\nSwapFree: 300000 kB\n") == "slow"
    assert memory_budget("MemAvailable: 32768 kB\nSwapFree: 400000 kB\n") == "slow"
    assert memory_budget("MemAvailable: 32767 kB\nSwapFree: 400000 kB\n") == "refuse"
    assert memory_budget("nope\n") == "ok"
    assert explain_voice(device=None, model="/m", engine=object(), meminfo=plenty) == VOICE_NO_MIC
    assert explain_voice(device="default", model=None, engine=object(), meminfo=plenty) == VOICE_NO_MODEL
    assert explain_voice(device="default", model="/m", engine=None, meminfo=plenty) == VOICE_NO_ENGINE
    assert explain_voice(device="default", model="/m", engine=object(), meminfo=tight) == VOICE_MEMORY
    assert explain_voice(device="default", model="/m", engine=object(), meminfo=patrick) is None
    assert explain_voice(device="default", model="/m", engine=object(), meminfo=plenty) is None

    blocked, _bot = _voice_chat(bots)
    blocked["voice_check"] = lambda: None
    blocked["bots"][0]["webhook"] = ""
    assert on_voice_event(blocked, 1) is False
    assert blocked.get("voice_job") is None
    blocked["screen"] = "list"
    blocked["bots"][0]["webhook"] = "https://example.invalid/hook"
    assert on_voice_event(blocked, 1) is False

    missing, _bot = _voice_chat(bots)
    missing["voice_check"] = lambda: VOICE_NO_MIC
    assert on_voice_event(missing, 1)
    assert missing["voice_status"] == VOICE_NO_MIC
    assert missing.get("voice_job") is None
    assert on_voice_event(missing, 0) is False
    assert on_voice_event(missing, 2) is False
    noted = render(missing)
    missing["voice_status"] = None
    assert render(missing).buf != noted.buf
    missing["voice_check"] = lambda: VOICE_NO_MODEL
    assert on_voice_event(missing, 1)
    assert missing["voice_status"] == VOICE_NO_MODEL
    assert on_key(missing, KEY_F)
    assert missing["chats"]["chief-of-staff"]["input"] == "f"
    assert missing["voice_status"] is None
    assert not on_key(missing, KEY_TAB)
    assert missing["chats"]["chief-of-staff"]["input"] == "f"

    state, bot = _voice_chat(bots)
    ensure_chat(state, bot)["input"] = "Hi"

    def heard(box, text):
        def runner(current, item, stop):
            assert current.get("voice_job") is not None
            stop.wait(2)
            if current["voice_cancel"].is_set():
                return
            box.append(text)
            current["inbox"].put(("voice", safe_id(item), text))
        return runner

    heard_text = []
    state["voice_check"] = lambda: None
    state["voice_runner"] = heard(heard_text, "there")
    assert on_voice_event(state, 1)
    assert state["voice_status"] == VOICE_RECORDING
    assert not on_key(state, KEY_X)
    assert ensure_chat(state, bot)["input"] == "Hi"
    job = state["voice_job"]
    first = job
    assert on_voice_event(state, 2) is False
    assert state["voice_job"] is first
    assert on_voice_event(state, 0)
    assert state["voice_status"] == VOICE_WORKING
    job.join(timeout=2)
    assert not job.is_alive()
    assert drain_inbox(state)
    chat = state["chats"]["chief-of-staff"]
    assert chat["input"] == "Hi there"
    assert chat["messages"] == []
    assert chat["pending"] == []
    assert state["voice_status"] is None
    assert heard_text == ["there"]
    assert not on_key(state, KEY_ENTER, repeat=True)
    assert chat["input"] == "Hi there"

    chat["input"] = "x" * MAX_INPUT
    state["inbox"].put(("voice", "chief-of-staff", "more"))
    assert drain_inbox(state)
    assert chat["input"] == "x" * MAX_INPUT
    assert state["voice_status"] == VOICE_FULL
    sample = {"input": ""}
    assert apply_voice_text(sample, "  hello   there ") == "ok"
    assert sample["input"] == "hello there"

    cancelled, cancel_bot = _voice_chat(bots)
    leaked = []
    cancelled["voice_check"] = lambda: None
    cancelled["voice_runner"] = heard(leaked, "nope")
    assert on_voice_event(cancelled, 1)
    cancel_job = cancelled["voice_job"]
    assert apply_esc(cancelled, 0.1)
    assert cancelled["screen"] == "list"
    assert not cancelled["quit"]
    cancel_job.join(timeout=2)
    assert not drain_inbox(cancelled)
    assert leaked == []
    assert "chief-of-staff" not in cancelled["chats"] or cancelled["chats"]["chief-of-staff"]["input"] == ""

    broken, _bot = _voice_chat(bots)

    def explode(_current, _item, _stop):
        raise RuntimeError("disk")

    broken["voice_check"] = lambda: None
    broken["voice_runner"] = explode
    assert on_voice_event(broken, 1)
    for _ in range(50):
        if drain_inbox(broken):
            break
        time.sleep(0.01)
    assert broken["voice_status"] == VOICE_FAIL
    assert broken["chats"]["chief-of-staff"]["input"] == ""
    assert broken["chats"]["chief-of-staff"]["messages"] == []


def _type(state, text, shift=False):
    for ch in text:
        code = next(code for code, glyph in LETTERS.items() if glyph == ch.lower())
        assert on_key(state, code, shift or ch.isupper())


def _test_typing(bots):
    bot = dict(bots[0])
    bot["webhook"] = "https://example.invalid/hook"
    state = new_state([bot])
    state["assume_key"] = True
    state["reply_url"] = "http://device.example.ts.net:47615/reply"
    state["screen"] = "chat"
    state["history_dir"] = None
    _type(state, "Hi")
    chat = state["chats"]["chief-of-staff"]
    assert chat["input"] == "Hi"
    assert on_key(state, KEY_BACKSPACE)
    assert chat["input"] == "H"
    assert on_key(state, 26)
    assert chat["input"] == "H!"
    for _ in range(8):
        chat["messages"].append({"role": "me", "text": "line", "id": str(len(chat["messages"]))})
    assert on_key(state, KEY_UP)
    assert chat["scroll"] == 1
    assert on_key(state, KEY_F)
    assert chat["input"].endswith("f")
    assert chat["scroll"] == 1
    assert on_key(state, KEY_DOWN)
    assert chat["scroll"] == 0
    bare = new_state(bots)
    bare["screen"] = "chat"
    bare["keys_dir"] = os.path.join(bare["keys_dir"], "missing")
    bare["history_dir"] = None
    assert not on_key(bare, KEY_F)
    assert "chief-of-staff" not in bare["chats"]


def _test_history_cap():
    state = new_state([])
    messages = [{"role": "me", "text": str(i), "id": str(i)} for i in range(60)]
    save_history(state, "chief-of-staff", messages)
    loaded = load_history(state, "chief-of-staff")
    assert [msg["text"] for msg in loaded] == [str(i) for i in range(10, 60)]


def _test_bind_and_source():
    assert reply_source_allowed("100.64.0.1")
    assert reply_source_allowed("100.127.255.254")
    assert reply_source_allowed("fd7a:115c:a1e0::1")
    assert reply_source_allowed("fd7a:115c:a1e0:ffff::abcd")
    assert reply_source_allowed("::ffff:100.64.0.2")
    for blocked in (
        "127.0.0.1",
        "::ffff:127.0.0.1",
        "127.0.0.2",
        "192.168.1.20",
        "10.0.0.5",
        "100.63.255.255",
        "100.128.0.1",
        "fd7a:115c:a1e1::1",
        "::1",
        "localhost",
        "",
    ):
        assert not reply_source_allowed(blocked), blocked

    class Gate:
        client_address = ("192.168.4.4", 9)
        path = "/reply"
        command = "POST"

        def _send(self, code, body):
            self.code = code

    gate = Gate()
    ReplyHandler._route(gate)
    assert gate.code == 403

    state = new_state([])
    state["history_dir"] = None
    server = start_reply_server(state, port=0)
    try:
        names = [item.socket.getsockname()[0] for item in server.servers]
        assert names[0] == "0.0.0.0"
        assert "127.0.0.1" not in names
        port = server.server_address[1]
        assert _status(
            "http://127.0.0.1:{}/reply".format(port),
            json.dumps({"conversation_id": "c", "in_reply_to": "m", "text": "ok"}).encode(),
            "POST",
        ) == 403
    finally:
        stop_server(server)


def _deliver(state, path, payload=None, source="100.64.0.8", method="POST", raw=None, length=None):
    import io

    if raw is None:
        raw = b"" if payload is None else json.dumps(payload).encode("utf-8")
    handler = ReplyHandler.__new__(ReplyHandler)
    handler.client_address = (source, 1)
    handler.path = path
    handler.command = method
    handler.requestline = "{} {} HTTP/1.0".format(method, path)
    handler.request_version = "HTTP/1.0"
    handler.rfile = io.BytesIO(raw)
    handler.wfile = io.BytesIO()
    handler.close_connection = True
    handler.server = type("Box", (), {"state": state})()
    if length is False:
        handler.headers = {}
    else:
        handler.headers = {"Content-Length": str(len(raw) if length is None else length)}

    def capture(code, message=None):
        handler.code = code
        BaseHTTPRequestHandler.send_response(handler, code, message)

    handler.send_response = capture
    handler._route()
    return handler.code


def _test_reply_server():
    bots = [
        {"id": "chief-of-staff", "name": "Chief of staff", "webhook": "http://127.0.0.1/unused"},
        {"id": "other", "name": "Other", "webhook": "http://127.0.0.1/unused"},
    ]
    state = new_state(bots)
    state["history_dir"] = state["history_dir"]
    chief = ensure_chat(state, bots[0])
    other = ensure_chat(state, bots[1])
    chief["conversation_id"] = "conv-a"
    other["conversation_id"] = "conv-b"
    chief["messages"] = [
        {"role": "me", "text": "one", "id": "msg-1"},
        {"role": "me", "text": "two", "id": "msg-2"},
    ]
    chief["pending"] = ["msg-1", "msg-2"]

    def post(path, payload=None, method="POST", raw=None, length=None):
        return _deliver(state, path, payload, method=method, raw=raw, length=length)

    assert post("/reply", {
        "conversation_id": "conv-a",
        "in_reply_to": "msg-1",
        "text": "hello back",
    }) == 200
    assert drain_inbox(state)
    assert chief["messages"][-1]["text"] == "hello back"
    assert chief["messages"][-1]["role"] == "bot"
    assert chief["pending"] == ["msg-2"]
    assert other["messages"] == []
    saved = json.load(open(os.path.join(state["history_dir"], "chief-of-staff.json"), encoding="utf-8"))
    assert saved[-1]["text"] == "hello back"

    assert post("/reply", {
        "conversation_id": "conv-b",
        "in_reply_to": "nope",
        "text": "for the other bot",
    }) == 200
    assert drain_inbox(state)
    assert other["messages"][-1]["text"] == "for the other bot"
    assert chief["pending"] == ["msg-2"]
    assert WAITING in [line for _color, line in transcript_lines(chief)]

    assert post("/reply", {
        "conversation_id": "missing",
        "in_reply_to": "msg-2",
        "text": "nobody",
    }) == 200
    drain_inbox(state)
    assert chief["pending"] == ["msg-2"]
    assert all(msg["text"] != "nobody" for msg in chief["messages"])

    assert post("/nope", {"text": "x"}) == 404
    assert post("/reply", method="GET", raw=b"") == 405
    assert post("/reply", method="PUT", raw=b"{}") == 405
    assert post("/reply", {"text": 1}) == 400
    assert post("/reply", raw=b"x" * (MAX_BODY + 1), length=False) == 413
    assert chief["pending"] == ["msg-2"]
    assert _deliver(state, "/reply", {"text": "nope"}, source="127.0.0.1") == 403


class _CaptureHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        self.server.captured.append({
            "path": self.path,
            "headers": {key.lower(): value for key, value in self.headers.items()},
            "body": json.loads(raw.decode("utf-8")),
        })
        code = 503 if self.path == "/fail" else 204
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt, *args):
        return


def _test_webhook(tmp):
    secret = "test-secret-key"
    keys = os.path.join(tmp, "send-keys")
    os.makedirs(keys)
    with open(os.path.join(keys, "chief-of-staff"), "w", encoding="utf-8") as fh:
        fh.write("  " + secret + "\nignored\n")
    assert read_key("chief-of-staff", keys) == secret

    catcher = ThreadingHTTPServer(("127.0.0.1", 0), _CaptureHandler)
    catcher.captured = []
    ready = threading.Event()
    thread = threading.Thread(target=_serve, args=(catcher, ready), daemon=True)
    thread.start()
    catcher.thread = thread
    ready.wait(timeout=2)
    closed = ThreadingHTTPServer(("127.0.0.1", 0), _CaptureHandler)
    closed_port = closed.server_address[1]
    closed.server_close()
    try:
        port = catcher.server_address[1]
        bot = {
            "id": "chief-of-staff",
            "name": "Chief of staff",
            "webhook": "http://127.0.0.1:{}/hook".format(port),
        }
        state = new_state([bot])
        state["keys_dir"] = keys
        state["history_dir"] = os.path.join(tmp, "send-history")
        state["audit_path"] = os.path.join(tmp, "send-audit.sqlite")
        reply = "http://device.example.ts.net:47615/reply"
        state["reply_url"] = reply
        state["screen"] = "chat"
        state["sync_send"] = True
        _type(state, "hi")
        assert on_key(state, KEY_ENTER)
        assert len(catcher.captured) == 1
        got = catcher.captured[0]
        assert got["path"] == "/hook"
        assert got["headers"]["content-type"] == "application/json"
        assert got["headers"]["authorization"] == "Bearer " + secret
        assert set(got["body"]) == {"conversation_id", "message_id", "text", "reply_url"}
        assert got["body"]["text"] == "hi"
        assert got["body"]["reply_url"] == reply
        uuid.UUID(got["body"]["conversation_id"])
        uuid.UUID(got["body"]["message_id"])
        chat = state["chats"]["chief-of-staff"]
        assert chat["pending"] == [got["body"]["message_id"]]
        assert chat["input"] == ""
        saved = open(os.path.join(state["history_dir"], "chief-of-staff.json"), encoding="utf-8").read()
        assert secret not in saved
        assert "Bearer" not in saved

        _type(state, "yo")
        assert on_key(state, KEY_ENTER)
        second = catcher.captured[1]["body"]
        assert second["conversation_id"] == got["body"]["conversation_id"]
        assert second["message_id"] != got["body"]["message_id"]
        assert second["text"] == "yo"

        chat["input"] = "again"
        before = len(catcher.captured)
        assert not on_key(state, KEY_ENTER, repeat=True)
        assert len(catcher.captured) == before
        assert chat["input"] == "again"
        chat["input"] = ""

        bot["webhook"] = "http://127.0.0.1:{}/fail".format(port)
        _type(state, "nope")
        assert on_key(state, KEY_ENTER)
        assert chat["messages"][-1]["text"] == "send failed: HTTP 503"
        assert "nope" not in chat["pending"]

        bot["webhook"] = "http://127.0.0.1:{}/hook".format(closed_port)
        _type(state, "offline")
        assert on_key(state, KEY_ENTER)
        offline = chat["messages"][-1]
        assert offline["text"] == "offline"
        assert offline["status"] == "queued"
        assert QUEUED in [line for _color, line in transcript_lines(chat)]

        bot["webhook"] = ""
        before = len(chat["messages"])
        assert chat_notice(state, bot) == NO_WEBHOOK
        assert not on_key(state, KEY_ENTER)
        assert len(chat["messages"]) == before
        assert chat["input"] == ""
    finally:
        stop_server(catcher)


def _brightness(path):
    with open(path, encoding="utf-8") as fh:
        return int(fh.read().strip())


def _write_backlight(directory, current, maximum=100):
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "max_brightness"), "w", encoding="utf-8") as fh:
        fh.write("{}\n".format(maximum))
    bright = os.path.join(directory, "brightness")
    with open(bright, "w", encoding="utf-8") as fh:
        fh.write("{}\n".format(current))
    return bright


def _test_idle(tmp):
    directory = os.path.join(tmp, "backlight")
    bright = _write_backlight(directory, 80)
    light = Backlight(directory)
    assert light.open()
    assert light.saved == 80
    assert _brightness(bright) == 80

    def blank_holder(buf):
        def blank():
            buf["blanked"] = True
            buf["pixels"] = bytearray(8)

        return blank

    pixels = {"blanked": False, "pixels": bytearray(b"\xab" * 8)}
    power = IdlePower(60, 120, light, blank_holder(pixels), 0)
    assert power.timeout(0) == 0.25
    power.poll(59)
    assert power.phase == PHASE_ON
    assert _brightness(bright) == 80
    assert abs(power.timeout(59.9) - 0.1) < 0.001
    power.poll(60)
    assert power.phase == PHASE_DIM
    assert _brightness(bright) == dim_level(80)
    power.poll(119)
    assert power.phase == PHASE_DIM
    assert _brightness(bright) == 16
    power.poll(120)
    assert power.phase == PHASE_OFF
    assert _brightness(bright) == 0
    assert not pixels["blanked"]

    shifts = set()
    typed = []

    def feed(code, value, now):
        swallowed, redraw = handle_idle_key(power, shifts, code, value, now)
        if not swallowed and value in (1, 2):
            typed.append(code)
        return swallowed, redraw

    swallowed, redraw = feed(KEY_F, 1, 130)
    assert swallowed and not redraw
    assert power.phase == PHASE_ON
    assert _brightness(bright) == 80
    assert typed == []
    swallowed, _redraw = feed(KEY_F, 2, 130.2)
    assert swallowed
    swallowed, _redraw = feed(KEY_F, 0, 130.4)
    assert swallowed
    assert power.swallow is None
    swallowed, _redraw = feed(KEY_X, 1, 131)
    assert not swallowed
    assert typed == [KEY_X]

    power.poll(131 + 120)
    assert power.phase == PHASE_OFF
    assert _brightness(bright) == 0
    assert power.wake(260) is False
    assert power.phase == PHASE_ON
    assert _brightness(bright) == 80

    power.poll(260 + 60)
    assert power.phase == PHASE_DIM
    assert _brightness(bright) == 16
    try:
        try:
            raise RuntimeError("crash")
        finally:
            power.restore()
    except RuntimeError:
        pass
    assert power.phase == PHASE_ON
    assert _brightness(bright) == 80

    power.poll(260 + 61)
    assert power.phase == PHASE_DIM
    assert _brightness(bright) == 16
    stopped = {"quit": False}
    request_stop(stopped, power)
    assert stopped["quit"]
    assert _brightness(bright) == 80

    dim_only = IdlePower(60, 0, light, None, 0)
    dim_only.poll(500)
    assert dim_only.phase == PHASE_DIM
    assert _brightness(bright) == 16
    dim_only.restore()
    off_only = IdlePower(0, 30, light, None, 0)
    off_only.poll(29)
    assert off_only.phase == PHASE_ON
    assert _brightness(bright) == 80
    off_only.poll(30)
    assert off_only.phase == PHASE_OFF
    assert _brightness(bright) == 0
    off_only.restore()
    assert dim_level(1) == 1
    assert dim_level(4) == 1

    shift_power = IdlePower(60, 120, light, None, 0)
    shift_power.poll(120)
    held = {KEY_LEFTSHIFT}
    swallowed, _redraw = handle_idle_key(shift_power, held, KEY_LEFTSHIFT, 0, 121)
    assert swallowed and KEY_LEFTSHIFT not in held
    assert shift_power.phase == PHASE_ON
    shift_power.poll(121 + 120)
    held = set()
    swallowed, _redraw = handle_idle_key(shift_power, held, KEY_LEFTSHIFT, 1, 250)
    assert swallowed and KEY_LEFTSHIFT not in held
    swallowed, _redraw = handle_idle_key(shift_power, held, KEY_LEFTSHIFT, 0, 251)
    assert swallowed and KEY_LEFTSHIFT not in held
    shift_power.restore()

    bots = [{"id": "chief-of-staff", "name": "Chief of staff", "webhook": "https://example.invalid/hook"}]
    chat_state = new_state(bots)
    chat_state["screen"] = "chat"
    chat_state["assume_key"] = True
    chat_state["reply_url"] = "http://device.example.ts.net:47615/reply"
    chat_state["history_dir"] = None
    screen = IdlePower(chat_state["idle_dim"], chat_state["idle_off"], light, None, 0)
    screen.poll(120)
    assert _brightness(bright) == 0
    wake_shifts = set()
    swallowed, _redraw = handle_idle_key(screen, wake_shifts, KEY_F, 1, 121)
    assert swallowed
    assert "chief-of-staff" not in chat_state["chats"]
    swallowed, _redraw = handle_idle_key(screen, wake_shifts, KEY_F, 0, 122)
    assert swallowed
    assert not handle_idle_key(screen, wake_shifts, KEY_F, 1, 123)[0]
    assert on_key(chat_state, KEY_F)
    assert chat_state["chats"]["chief-of-staff"]["input"] == "f"

    screen.poll(123 + 120)
    assert screen.phase == PHASE_OFF
    chat = chat_state["chats"]["chief-of-staff"]
    chat["conversation_id"] = "conv-idle"
    chat["messages"] = [{"role": "me", "text": "hi", "id": "msg-idle"}]
    chat["pending"] = ["msg-idle"]
    chat_state["inbox"].put(("reply", "conv-idle", "msg-idle", "visible reply"))
    assert drain_inbox(chat_state)
    screen.wake(400)
    assert screen.phase == PHASE_ON
    assert _brightness(bright) == 80
    assert chat["messages"][-1]["text"] == "visible reply"
    assert chat["pending"] == []
    screen.restore()

    os.chmod(bright, 0o444)
    blocked = Backlight(directory)
    assert not blocked.open()
    fb = MemoryTarget(8)
    fb.buf[:] = b"\xab" * 8
    info = {"mm": fb, "smem_len": 8}

    def blank_fb():
        blank_framebuffer(info)

    dark = IdlePower(60, 120, blocked, blank_fb, 0)
    dark.poll(60)
    assert bytes(fb.buf) == b"\xab" * 8
    dark.poll(120)
    assert dark.phase == PHASE_OFF
    assert bytes(fb.buf) == b"\x00" * 8
    swallowed, redraw = handle_idle_key(dark, set(), KEY_F, 1, 121)
    assert swallowed and redraw
    assert dark.phase == PHASE_ON
    fb.buf[:] = b"\xcd" * 8
    swallowed, redraw = handle_idle_key(dark, set(), KEY_F, 0, 122)
    assert swallowed and not redraw
    swallowed, redraw = handle_idle_key(dark, set(), KEY_X, 1, 123)
    assert not swallowed and not redraw
    dark.restore()

    fb.buf[:] = b"\x11" * 8
    reply_dark = IdlePower(60, 120, blocked, blank_fb, 0)
    reply_dark.poll(120)
    assert bytes(fb.buf) == b"\x00" * 8
    assert reply_dark.wake(130) is True
    assert reply_dark.phase == PHASE_ON

    assert open_backlight(directory) is None
    disabled = IdlePower(0, 0, light, blank_fb, 0)
    disabled.poll(1000)
    assert disabled.phase == PHASE_ON
    assert not disabled.on_key(KEY_F, 1, 1001)
    assert _brightness(bright) == 80

    cfg = os.path.join(tmp, "idle.json")
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({
            "idle": False,
            "idle_dim": 10,
            "bots": [{"name": "N", "webhook": ""}],
        }, fh)
    _bots, _reply, idle = load_config(cfg)
    assert idle == (0, 0)
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({
            "idle_dim": 15,
            "idle_off": 45,
            "bots": [{"name": "N", "webhook": ""}],
        }, fh)
    _bots, _reply, idle = load_config(cfg)
    assert idle == (15, 45)
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({
            "idle_dim": 0,
            "idle_off": 0,
            "bots": [{"name": "N", "webhook": ""}],
        }, fh)
    _bots, _reply, idle = load_config(cfg)
    assert idle == (0, 0)
    with open(cfg, "w", encoding="utf-8") as fh:
        json.dump({"idle_dim": "soon", "bots": [{"name": "N", "webhook": ""}]}, fh)
    try:
        load_config(cfg)
    except ValueError:
        pass
    else:
        raise AssertionError("idle_dim must be numeric")

    print(
        "idle sim: dim={0} off=0 wake-swallowed next-typed restore={1} blank-wake redraw signal-restore reply-wake".format(
            dim_level(80),
            80,
        )
    )


def _test_outbox(tmp):
    secret = "audit-secret"
    keys = os.path.join(tmp, "q-keys")
    os.makedirs(keys)
    with open(os.path.join(keys, "chief-of-staff"), "w", encoding="utf-8") as fh:
        fh.write(secret + "\n")
    webhook = "http://hook.example/secret-path"
    bot = {"id": "chief-of-staff", "name": "Chief of staff", "webhook": webhook}
    audit = os.path.join(tmp, "queue-audit.sqlite")
    history = os.path.join(tmp, "q-history")
    reply = "http://device.example.ts.net:47615/reply"

    def offline(_url, _payload, _key):
        raise urllib.error.URLError("down")

    state = new_state([bot])
    state["keys_dir"] = keys
    state["history_dir"] = history
    state["audit_path"] = audit
    state["reply_url"] = reply
    state["screen"] = "chat"
    state["sync_send"] = True
    state["assume_key"] = True
    state["post"] = offline
    _type(state, "one")
    assert on_key(state, KEY_ENTER)
    _type(state, "two")
    assert on_key(state, KEY_ENTER)
    chat = state["chats"]["chief-of-staff"]
    assert [m["text"] for m in chat["messages"] if m.get("status") == "queued"] == ["one", "two"]
    assert chat["pending"] == []
    assert QUEUED in [line for _color, line in transcript_lines(chat)]
    conv = chat["conversation_id"]
    state["audit_db"].close()
    state["audit_db"] = None
    rows = sqlite3.connect(audit).execute(
        "SELECT text FROM outbox WHERE status='queued' ORDER BY id"
    ).fetchall()
    assert [row[0] for row in rows] == ["one", "two"]
    blob = open(audit, "rb").read()
    assert b"secret-path" not in blob
    assert secret.encode() not in blob
    assert b"Bearer" not in blob

    sent = []

    def online(_url, payload, key):
        assert key == secret
        assert payload["conversation_id"] == conv
        sent.append(payload["text"])
        return 204

    state2 = new_state([bot])
    state2["keys_dir"] = keys
    state2["history_dir"] = history
    state2["audit_path"] = audit
    state2["reply_url"] = reply
    state2["post"] = online
    chat2 = ensure_chat(state2, bot)
    assert chat2["conversation_id"] == conv
    loaded = [m["text"] for m in chat2["messages"] if m.get("status") == "queued"]
    assert loaded == ["one", "two"]
    flush_outbox(state2)
    drain_inbox(state2)
    assert sent == ["one", "two"]
    assert [m.get("status") for m in chat2["messages"]] == [None, None]
    assert chat2["pending"] == [m["id"] for m in chat2["messages"]]
    left = sqlite3.connect(audit).execute(
        "SELECT COUNT(*) FROM outbox WHERE status='queued'"
    ).fetchone()[0]
    assert left == 0
    kinds = sqlite3.connect(audit).execute(
        "SELECT kind, status FROM audit ORDER BY id"
    ).fetchall()
    assert ("prompt", "queued") in kinds
    assert ("send", "offline") in kinds
    assert ("send", "sent") in kinds
    state2["audit_db"].close()


def _test_speak(tmp):
    bot = {"id": "chief-of-staff", "name": "Chief of staff", "webhook": "https://example.invalid/hook"}
    state = new_state([bot])
    state["screen"] = "chat"
    state["assume_key"] = True
    state["reply_url"] = "http://device.example.ts.net:47615/reply"
    state["history_dir"] = None
    state["audit_path"] = os.path.join(tmp, "speak-audit.sqlite")
    assert on_key(state, KEY_LEFTALT)
    assert state["voice_status"] == NOTHING_TO_READ
    chat = state["chats"]["chief-of-staff"]
    chat["messages"] = [{"role": "me", "text": "hi"}, {"role": "bot", "text": "hello there"}]
    state["speak_argv"] = ["sleep", "30"]
    assert on_key(state, KEY_LEFTMETA)
    assert state["voice_status"] == SPEAKING
    assert speech_alive(state)
    proc = state["speech_proc"]
    assert stop_speech(state)
    assert not speech_alive(state)
    proc.wait(timeout=1)
    assert on_key(state, KEY_LEFTALT)
    assert speech_alive(state)
    assert stop_speech(state)
    state["speak_argv"] = ["missing-espeak-binary"]
    assert speak_latest(state, bot)
    assert state["voice_status"] == NO_ESPEAK


def _test_status_and_clear(tmp):
    root = os.path.join(tmp, "power")
    gauge = os.path.join(root, "bq27220-0")
    usb = os.path.join(root, "usb")
    other = os.path.join(root, "other-battery")
    os.makedirs(gauge)
    os.makedirs(usb)
    os.makedirs(other)
    for directory, kind, capacity, status in (
        (gauge, "Battery", "76", "Charging"),
        (usb, "USB", "10", "Charging"),
        (other, "Battery", "12", "Discharging"),
    ):
        with open(os.path.join(directory, "type"), "w", encoding="utf-8") as fh:
            fh.write(kind + "\n")
        with open(os.path.join(directory, "capacity"), "w", encoding="utf-8") as fh:
            fh.write(capacity + "\n")
        with open(os.path.join(directory, "status"), "w", encoding="utf-8") as fh:
            fh.write(status + "\n")
    assert read_battery(root) == {"percent": 76, "charging": True}
    with open(os.path.join(gauge, "status"), "w", encoding="utf-8") as fh:
        fh.write("Discharging\n")
    assert read_battery(root) == {"percent": 76, "charging": False}
    with open(os.path.join(gauge, "status"), "w", encoding="utf-8") as fh:
        fh.write("Full\n")
    assert read_battery(root)["charging"] is False
    with open(os.path.join(gauge, "capacity"), "w", encoding="utf-8") as fh:
        fh.write("nope\n")
    assert read_battery(root) == {"percent": 12, "charging": False}
    assert read_battery(os.path.join(tmp, "missing-power")) is None
    assert parse_battery(None, "Charging") is None
    assert parse_battery("101", "Charging") is None

    strong = (
        "Inter-| sta-|   Quality        |   Discarded packets               | Missed | WE\n"
        " face | tus | link level noise |  nwid  crypt   frag  retry   misc | beacon | 22\n"
        " wlan0: 0000   70.  -40.  -256        0      0      0      0      0        0\n"
    )
    high = parse_wireless(strong)
    assert high["connected"] is True and high["bars"] == 4 and high["percent"] == 100
    weak = parse_wireless("wlan0: 0000   20.  -70.  -256 0 0 0 0 0 0\n")
    assert weak["connected"] is True and weak["bars"] == 1
    assert parse_wireless("wlan0: 0000    0.    0.  -256 0 0 0 0 0 0\n")["connected"] is False
    assert parse_wireless("Inter-| sta-|\n face | tus |\n")["connected"] is False
    wireless = os.path.join(tmp, "wireless")
    with open(wireless, "w", encoding="utf-8") as fh:
        fh.write(strong)
    assert read_wifi(wireless)["bars"] == 4
    assert read_wifi(os.path.join(tmp, "no-wireless")) is None

    bots = [{"id": "chief-of-staff", "name": "Chief of staff", "webhook": "https://example.invalid/hook"}]
    state = new_state(bots)
    state["screen"] = "chat"
    state["assume_key"] = True
    state["reply_url"] = "http://device.example.ts.net:47615/reply"
    state["history_dir"] = os.path.join(tmp, "clear-history")
    state["battery"] = {"percent": 76, "charging": True}
    state["wifi"] = {"connected": True, "bars": 3, "percent": 62}
    _type(state, "Hi")
    chat = state["chats"]["chief-of-staff"]
    chat["messages"] = [
        {"role": "me", "text": "hello", "id": "msg-keep"},
        {"role": "bot", "text": "there", "in_reply_to": "msg-keep"},
    ]
    chat["pending"] = ["msg-keep"]
    conv = chat["conversation_id"]
    save_history(state, "chief-of-staff", chat["messages"])
    plain = render(new_state(bots))
    marked = render(state)
    assert plain.buf != marked.buf
    assert on_key(state, KEY_L)
    assert chat["input"].endswith("l")
    assert not chat.get("confirm_clear")
    assert on_key(state, KEY_L, ctrl=True)
    assert chat["confirm_clear"] is True
    assert chat["messages"]
    assert "clear?" in CLEAR_HINT
    assert on_key(state, KEY_ESC)
    assert not chat["confirm_clear"]
    assert state["screen"] == "chat"
    assert on_key(state, KEY_L, ctrl=True)
    assert on_key(state, KEY_L, ctrl=True)
    assert chat["messages"] == []
    assert chat["pending"] == ["msg-keep"]
    assert chat["conversation_id"] == conv
    assert not chat["confirm_clear"]
    saved = json.load(open(os.path.join(state["history_dir"], "chief-of-staff.json"), encoding="utf-8"))
    assert saved == []
    chat["messages"] = [{"role": "me", "text": "again", "id": "msg-2"}]
    chat["pending"] = ["msg-2"]
    save_history(state, "chief-of-staff", chat["messages"])
    assert on_key(state, KEY_L, ctrl=True)
    assert not on_key(state, KEY_ENTER, repeat=True)
    assert chat["confirm_clear"] is True
    assert on_key(state, KEY_ENTER)
    assert chat["messages"] == []
    assert chat["pending"] == ["msg-2"]
    state["inbox"].put(("reply", conv, "msg-2", "still here"))
    assert drain_inbox(state)
    assert chat["messages"][-1]["text"] == "still here"
    assert chat["pending"] == []
    saved = json.load(open(os.path.join(state["history_dir"], "chief-of-staff.json"), encoding="utf-8"))
    assert saved[-1]["text"] == "still here"
    with open(os.path.join(gauge, "capacity"), "w", encoding="utf-8") as fh:
        fh.write("76\n")
    with open(os.path.join(gauge, "status"), "w", encoding="utf-8") as fh:
        fh.write("Charging\n")
    state["status_at"] = 0
    assert poll_status(state, STATUS_REFRESH_SEC - 1, root, wireless) is False
    state["battery"] = {"percent": 1, "charging": False}
    state["wifi"] = None
    state["status_at"] = None
    assert poll_status(state, 0, root, wireless) is True
    assert state["battery"] == {"percent": 76, "charging": True}
    assert state["wifi"]["bars"] == 4


def _pixel(surf, x, y):
    i = (y * surf.w + x) * 3
    return (surf.buf[i], surf.buf[i + 1], surf.buf[i + 2])


def main(argv):
    if "--self-test" in argv:
        return self_test()
    if "--write-icon" in argv:
        path = argv[argv.index("--write-icon") + 1]
        write_png(path, draw_icon())
        return 0

    message = None
    bots = []
    file_reply = None
    idle = None
    try:
        bots, file_reply, idle = load_config(resolve_config())
    except (OSError, ValueError) as exc:
        message = str(exc)
    state = new_state(bots, message)
    if idle is not None:
        state["idle_dim"], state["idle_off"] = idle

    if "--dump-screenshots" in argv:
        directory = argv[argv.index("--dump-screenshots") + 1]
        dump_screenshots(directory, state)
        return 0

    state["reply_url"] = resolve_reply_url(file_reply, detect_reply_host())

    if not sys.platform.startswith("linux"):
        print("grok-bots draws to the Linux framebuffer.", file=sys.stderr)
        return 1
    try:
        return run_device(state)
    except OSError as exc:
        print("grok-bots: {}".format(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
