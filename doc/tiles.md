# Making your own tiles

## By hand

For anything the **＋** tile does not offer (a Steam game, an emulator, a script),
create a `.desktop` file in the tiles folder:

- Linux: `~/.config/kasual-desktop/apps/`
- Windows: `%APPDATA%\kasual-desktop\apps\`

For example, `~/.config/kasual-desktop/apps/witcher3.desktop`:

```ini
[Desktop Entry]
Type=Application
Name=The Witcher 3
Exec=steam steam://rungameid/292030
Categories=Game
X-Kasual-Icon=fa5s.dragon
X-Kasual-Color=#8b0000
X-Kasual-RecallMenuTrigger=HOME_HOLD
X-Kasual-Order=20
```

| Key | Meaning |
|---|---|
| `Name` | Tile label (required). |
| `Exec` | Command and arguments (required). On Windows usually the path to a `.lnk` or `.exe`. |
| `Categories` | Include `Game` for games: it enables the [performance overlay](hud.md) for them. |
| `Icon` | System icon name, used when `X-Kasual-Icon` is not given. |
| `X-Kasual-Icon` | A [QtAwesome](https://github.com/spyder-ide/qtawesome) icon name, e.g. `fa5s.gamepad`, `fa5b.steam`. |
| `X-Kasual-Color` | Tile colour (default `#2e3440`). |
| `X-Kasual-RecallMenuTrigger` | The shortcut that opens the Home menu over this app: `HOME_PRESS`, `HOME_HOLD`, `SELECT_START_PRESS`, `SELECT_START_HOLD`, `START_HOLD` or `SELECT_HOLD` (held for a second). `GLOBAL`: always the global setting. `GLOBAL_LEAVING_HOME`: the global setting, except that a press of Home becomes holding it. Without the key a game or a recommended app follows its library's setting, and any other tile the global one. |
| `X-Kasual-MinimizeOnLaunch` | `true`: Kasual Desktop minimizes its home screen when the app starts in a window, so your desktop environment's own desktop shows around it. By default the home screen stays behind the window. Set from the tile's settings. |
| `X-Kasual-Order` | Position on the bar; lower goes first. |
| `X-Kasual-Env` | Extra environment variables, `KEY=value;KEY2=value2`. |
| `X-Kasual-HideGraceMs` | How long Kasual Desktop stays on screen after launching, in milliseconds (default `0`). |

Kasual Desktop reads the folder at startup, so restart it after adding a file.

## A web page as a tile

To give a site of your own its own tile, create one [by hand](#by-hand) with this
`Exec`:

```ini
Exec=/usr/share/kasual-desktop/apps/web/web.sh https://example.com
```

On Windows run the script with Kasual Desktop's own Python, with your user name in
place of `you`:

```ini
Exec="C:\\Users\\you\\AppData\\Local\\Programs\\Kasual Desktop\\python\\pythonw.exe" "C:\\Users\\you\\AppData\\Local\\Programs\\Kasual Desktop\\apps\\web\\web.py" https://example.com
```
