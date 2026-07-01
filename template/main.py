import sys
import os
import json
import ctypes
import threading

_here = os.path.dirname(os.path.abspath(__file__))
_root = os.path.abspath(os.path.join(_here, '..', '..'))
if _root not in sys.path:
    sys.path.insert(0, _root)


def _emit(type_, **kwargs):
    sys.stdout.write(json.dumps({'type': type_, **kwargs}) + '\n')
    sys.stdout.flush()


def _load_config():
    for i, arg in enumerate(sys.argv[1:]):
        if arg == '--config':
            try:
                path = sys.argv[i + 2]
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (IndexError, FileNotFoundError, json.JSONDecodeError):
                pass
    path = os.path.join(_here, 'config.json')
    if not os.path.isfile(path):
        _emit('log', level='error', message=f'config.json not found: {path}')
        raise SystemExit(1)
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


try:
    _cfg = _load_config()
except SystemExit:
    raise
except Exception as exc:
    _emit('log', level='error', message=f'failed to load config: {exc}')
    raise SystemExit(1)

if _cfg.get('require_admin', True):
    try:
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin()) if os.name == 'nt' else (os.geteuid() == 0)
        if not is_admin:
            _emit('log', level='warn', message='not running as admin — some features may fail')
    except Exception:
        pass

import pygamesbot as bot
from pygamesbot import CoordMode
from pygamesbot.platform.dispatcher import is_window_focused as _is_window_focused
from shared import hk, DiscordNotifier
from modules.game import Game

bot.options.coord_mode = CoordMode.WINDOW
bot.options.action_cooldown = _cfg.get('action_cooldown', 0.1)
bot.options.force_focus = _cfg.get('force_focus', True)
bot.options.restore_focus_after_action = _cfg.get('restore_focus_after_action', False)
bot.options.click_hold_duration = _cfg.get('click_hold_duration', 0.05)
bot.options.click_interval = _cfg.get('click_interval', 0.15)

bot.target(
    title=_cfg.get('window_title', ''),
    process_name=_cfg.get('window_exe', ''),
)

hk.start_listening()

discord = DiscordNotifier(config_dict=_cfg.get('discord', {}))
_game = Game(_cfg, bot)


class MacroStopped(Exception):
    pass


_EXIT = False
_hwnd = None
_FOCUS_POLL = _cfg.get('focus_poll_interval', 0.5)


def _halt():
    hk._stop_event.set()
    hk._start_event.clear()


def _exit():
    global _EXIT
    _EXIT = True
    _halt()


def ensure_running():
    if _EXIT or not hk.is_running():
        raise MacroStopped


def _focus_watcher(hwnd, stop):
    while not stop.wait(timeout=_FOCUS_POLL):
        if not _is_window_focused(hwnd=hwnd):
            _emit('log', level='warn', message='window lost focus — stopped')
            _halt()
            return


def _start_focus_monitor(hwnd):
    stop = threading.Event()
    t = threading.Thread(target=_focus_watcher, args=(hwnd, stop), daemon=True, name='focus-monitor')
    t.start()
    return t, stop


def _resize_and_focus():
    global _hwnd
    x, y, w, h = _cfg.get('window_position', [0, 0, 816, 638])
    bot.set_window_geometry(x, y, w, h)
    _hwnd = bot.force_focus(take_away_focus=False)
    discord.set_window_bounds(x, y, w, h)


discord.set_status_callback(lambda: f'running: {hk.is_running()}')
discord.set_start_callback(lambda: (hk._stop_event.clear(), hk._start_event.set()))
discord.set_stop_callback(_exit)
discord.start_listener()


def _run_loop():
    global _hwnd
    try:
        while not _EXIT:
            hk.wait_for_start()
            if _EXIT:
                break

            _emit('log', level='info', message='started')
            _emit('status', running=True)

            try:
                _resize_and_focus()
            except Exception as exc:
                _emit('log', level='error', message=f'window not found: {exc}')
                discord.on_error('game window not found — open it and retry')
                hk.reset()
                continue

            _ft, _fs = _start_focus_monitor(_hwnd)
            discord.on_start()

            try:
                while hk.is_running() and not _EXIT:
                    ensure_running()
                    _game.tick()
                    hk.wait(0.2)
            except MacroStopped:
                pass
            except Exception as exc:
                _emit('log', level='error', message=f'unhandled error: {exc}')
                discord.on_error(str(exc))
            finally:
                _fs.set()
                _ft.join(timeout=_FOCUS_POLL + 0.5)
                _hwnd = None
                _halt()
                hk.reset()
                discord.on_stop()
                _emit('log', level='info', message='stopped')
                _emit('status', running=False)

    except KeyboardInterrupt:
        _exit()


def _stdin_loop():
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            cmd = json.loads(raw)
        except json.JSONDecodeError:
            continue
        t = cmd.get('type')
        if t == 'start':
            hk._stop_event.clear()
            hk._start_event.set()
        elif t == 'stop':
            _exit()
        elif t == 'config':
            data = cmd.get('data', {})
            discord.reload_config(data.get('discord', {}))


threading.Thread(target=_stdin_loop, daemon=True, name='stdin').start()

_macro_thread = threading.Thread(target=_run_loop, daemon=True, name='macro-loop')
_macro_thread.start()
_macro_thread.join()
