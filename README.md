# BayaApp-Macros

macro registry for [BayaApp](https://github.com/fisiaque/BayaApp). each top-level folder containing a `main.py` is automatically discoverable and installable from the app.

## structure

```
my-macro/
├── main.py          # entry point, do not rename
├── config.json      # settings (window, discord, cooldowns)
└── modules/
    └── game.py      # your macro logic goes here
```

## creating a macro

1. copy the `template/` folder and rename it to your macro's name (lowercase, hyphens ok — no spaces)
2. edit `modules/game.py` — put all your logic in `tick()`, it is called in a loop while the macro is running
3. fill in `config.json` with the target window title and exe
4. open a pr or push directly if you have access

## game.py

```python
class Game:
    def __init__(self, cfg, bot):
        self._cfg = cfg  # parsed config.json
        self._bot = bot  # pygamesbot instance

    def tick(self):
        # called repeatedly while running
        # use self._bot to click, move, read pixels etc.
        pass
```

## config.json fields

| field | description |
|---|---|
| `window_title` | partial or exact title of the target window |
| `window_exe` | process name, e.g. `game.exe` |
| `window_position` | `[x, y, width, height]` the window is resized to |
| `require_admin` | whether the macro needs elevated privileges |
| `force_focus` | bring the window to front before each action |
| `action_cooldown` | seconds between bot actions |
| `discord.bot_token` | discord bot token for slash commands |
| `discord.webhook_url` | webhook for one-way notifications |
| `discord.whitelisted_ids` | discord user ids allowed to control the bot |
| `discord.guild_id` | guild to register slash commands in |
| `discord.channel_id` | restrict bot commands to this channel |

## discord commands

if a bot token is configured, the macro exposes:

| command | description |
|---|---|
| `/status` | ping and running state |
| `/start` | start the macro |
| `/stop` | stop the macro |
| `/cmd screenshot` | screenshot the target window (requires Pillow) |
| `/cmd shutdown` | shut down the pc in 15 s |
| `/cmd cancel` | cancel a pending shutdown |

## dependencies

```
pygamesbot
discord.py      # optional, for bot commands
requests        # optional, for webhooks
Pillow          # optional, for screenshots
```
