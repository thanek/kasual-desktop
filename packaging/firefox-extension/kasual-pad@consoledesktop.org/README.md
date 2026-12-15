# Kasual Desktop Pad (Firefox extension, proof of concept)

Gamepad navigation for streaming services and web pages opened by Kasual Desktop in a Firefox kiosk window. Netflix has its own adapter; any other page gets the generic one described under [Web pages](#web-pages).

In the Netflix tile, the pad comes from Kasual Desktop over the bridge described below: buttons already named by position, whatever pad is in hand and however it is remapped in Kasual Desktop. `src/kasual_desktop_pad.js` hands it on in the shape of a standard-mapped Gamepad, so intents, auto-repeat, stick scrolling and the diagnostics panel read it as they read any pad.

Anywhere else (an ordinary Firefox window, or without the bridge) the extension reads the pad through the Gamepad API inside the page, so a page sees the pad only after the first button press. Netflix is a single-page app, so this matters only after a full page load.

## Controls

Intents carry the same names as the navigation events in `lib/kasual_kit/navigation.py`, so the buttons keep their meaning across the system; `close` (X) is the extension's own.

| Pad | Browsing | Watching | Player controls |
|---|---|---|---|
| D-pad / left stick | move focus | ←/→ seek 10 s, ↑/↓ show controls | move focus |
| A | activate | play / pause | activate |
| B | close dialog, go back | leave player | hide controls |
| X | search (opens the on-screen keyboard) | – | – |
| Y | – | skip intro / recap, next episode | skip intro / recap, next episode |
| LB / RB | previous / next page of the row | seek 30 s | – |
| LT / RT | previous / next section (navigation bar, billboard, each carousel) | volume | volume |
| Right stick ↑/↓ | scroll freely, faster the further it is tilted; focus moves to the row in the middle once it leaves the screen | – | – |

A keyboard drives the same actions with the Kasual Desktop keys: arrows for the D-pad, Enter for A, Escape for B, Space for Y, `[` / `]` for LB / RB and `-` / `=` for LT / RT, and two of the extension's own: Q for X and the Menu key for Start (`src/key_source.js`). Space, Q, brackets, minus and equals act only while the hint bar offers their button, so elsewhere they keep their usual meaning (Space scrolls a page), and stay ordinary characters while a text field has focus. The first key pressed after the pad tells Kasual Desktop (through the bridge, `KeysUsed`), which then draws the hint bar with the keys, Q and Menu included, as on its own screens; the pad switches it back.

In the player, moving over the controls opens nothing. A on the audio and subtitles, speed or episodes button opens its panel with the focus on the option in use; the D-pad then stays inside the panel, A picks and B closes it, back onto the button. A on the volume button only mutes and unmutes, through Netflix's own M shortcut, so the volume slider never shows. The fullscreen button is hidden while the window is fullscreen.

On a title's details, A on the rate button puts the focus into the rating popup; B closes the popup, back onto the button. The message Netflix shows after a first rating takes the focus as well; A or B closes it.

The on-screen keyboard also opens when A is pressed on a text field. On it: A types the selected key, X deletes, Y adds a space, LB is Shift (latched until pressed again, also with the ⇧ key): capitals and the symbols of a US layout, `!@#$%^&*()_+`, `{}`, `:"|`, `<>?`, LT switches to Polish letters (a→ą, z→ż, x→ź…), RT is Done and B closes it. The right stick moves the text cursor: ←/→ by a character, ↑/↓ by a line in a multi-line field; typing and deleting happen at the cursor, and the preview keeps it in view.

Typing on a keyboard while it is open goes through it: the typed key lights up, the text shows in its preview, Backspace deletes, Enter and Escape close it.

Kasual Desktop draws the hint bar, in its own theme and with the glyphs of the pad it holds: the extension only says which buttons do what on the current screen (`src/hints.js`, labels from `_locales/`), and while watching it takes the hints back after a few seconds without input. While Kasual Desktop's own screens hold the pad (its Home menu over Netflix, say), its bar shows their hints instead.

An extension cannot reach the session bus, so `apps/web/kasual_desktop_bridge.py` attaches to Kasual Desktop's apps channel there (see `lib/kasual_kit/README.md`), passes on over native messaging who holds the pad, its family, the hint bar margin and, in the Netflix tile, the pad frames, and hands the extension's hints to Kasual Desktop. Firefox starts the bridge from the `org.consoledesktop.kasual_desktop` host manifest: `make stage` puts it in `/usr/lib/mozilla/native-messaging-hosts/` and `/usr/lib64/mozilla/native-messaging-hosts/`, and `tools/reinstall_firefox_extension.sh` installs one that points at the repository. Without the bridge there is no hint bar. Firefox keeps an extension's messages in the profile's `startupCache` until its version changes, so the build stamps Kasual Desktop's version into the manifest (`1.4.0.8` for eight commits past 1.4.0; `packaging/firefox-extension/extension_version.py`), and the reinstall script, which serves changes not yet committed, empties the kiosk profiles' `startupCache`.

Navigation plays the Kasual Desktop feedback cues. `make firefox-extension` copies them from the repository's `assets/sounds/` (Firefox does not serve symlinks leading out of an extension). The background script plays them, which keeps them clear of the page's CSP and autoplay policy.

Through the Gamepad API, for the 8BitDo Ultimate, Firefox on Linux reports the top face button (Y) as standard index 2 and the left one (X) as 3, the reverse of the W3C layout. The extension follows what Firefox reports: index 2 is Actions (Y), index 3 is Close (X).

While browsing, Netflix's own focus styling marks the focused element. In the player the extension marks it itself (`data-kasual-pad-focus`, styled in `src/sites/netflix.css`): controls grow the way Netflix enlarges them under the mouse, everything else gets a ring.

Under test (the bridge started with `KD_TEST_API=1`, which Kasual Desktop hands down to the apps it launches), the extension also takes pages on `http://127.0.0.1`: `src/background/site_registration.js` registers the manifest's content scripts there with the site adapter swapped for `src/sites/test_page.js`, a plain page of focusable elements, and reloads the open ones. The behavioral scenario `web_kiosk` drives the kiosk through it. Without the flag nothing is registered, so a local page in an ordinary Firefox stays untouched.

F9 on a keyboard toggles a diagnostics panel with the pad id, mapping, pressed button indices, axes and the resulting intents.

## Web pages

The kiosk launcher (`apps/web/web.sh`) exports `KASUAL_DESKTOP_KIOSK=1`; the bridge Firefox starts inherits it and asks the extension to browse the web. Only then does `src/background/site_registration.js` register the generic adapter (`src/sites/web.js`) on every page except the hosts with an adapter of their own (Netflix, the test page), in every frame. The bridge often answers after the kiosk's first page has started loading, so every page that finishes loading is also checked and given the adapter if it has none. An ordinary Firefox window never gets it.

| Pad | Web page |
|---|---|
| D-pad / left stick | move focus; when the next target is more than a reading step off screen, scroll by that step instead, so text between links can be read |
| A | activate; a link opening a new tab opens in this one |
| B | close the address bar, a dialog or an open popup menu; never leaves the page, so one press too many costs nothing |
| X | address bar (the on-screen keyboard opens on it): an address goes there, anything else is searched with the profile's default engine |
| LB / RB | back / forward |
| LT / RT | previous / next section: headings and landmarks |
| Right stick ↑/↓ | scroll freely |
| L3 held + right stick ↑/→ or ↓/← | zoom in or out |
| Start | browser menu |

Start opens the browser menu at the top (`src/browser_menu.js`): the page's title and full address, then enter an address, the bookmarks, add the page to them (or remove it), reload, back, forward and the home page, the address the tile opened (`web.sh` hands it to the bridge in `KASUAL_DESKTOP_HOME_PAGE`). The D-pad picks, A runs, B or Start closes it. On a keyboard the Menu key stands for Start. Whenever the tab reaches another host, its name shows at the top for a few seconds (`src/address_toast.js`), except on the extension's own pages, whose host is only an internal id.

Focus candidates are links, buttons, form fields, `summary`, the ARIA widget roles and, for controls built from bare elements with a click handler, the outermost element under a pointing-hand cursor (`cursor: pointer`), all looked up in the rendered tree: open shadow roots and what their slots show. A dialog keeps the focus to itself: a modal `<dialog>` (`:modal`, also inside shadow roots, as in Home Assistant), else `role="dialog"` or `aria-modal`; B asks a `<dialog>` to close (`requestClose`), so the page's own handlers run. The ring, the menu, the address bar and the on-screen keyboard are popovers on the top layer, above modal dialogs. Moving up and down keeps to the column travelled, measured to the edges of the targets, so a full-width element does not pull the focus to the middle of the page. The extension draws its own ring around the focused element (`src/focus_ring.js`), since many pages hide the outline. When the page moves the focus to a candidate itself (a field focused on load, a code entry passing on to the next digit), the pad's focus follows it (`src/spatial_focus.js`). Done on the on-screen keyboard (or Enter) submits the field's form.

A frame that takes the focus, a cookie consent dialog served from another domain for instance, gets the pad: the parent frame tells it through `postMessage` (`src/frame_handover.js`) and stays quiet until the focus comes back. A dialog with nothing focusable but a frame hands the focus to that frame.

Bookmarks are kept by the extension (`storage.local`, `src/background/bookmarks.js`); the first one is Kasual Desktop's GitHub page. They are listed on an extension page (`src/bookmarks/`), which loads the same scripts as any web page (`src/extension_page.js`), so the pad works there the same way (the background script sends pad frames to extension pages too). Each bookmark shows its site's icon, or the first letter of the host when none could be fetched. The background script looks the icon up (`src/background/site_icon.js`) when a page is bookmarked, and again when the list opens for bookmarks still without one: the largest icon the page declares, then `/favicon.ico`, then the icon of the tab; the picture is stored with the bookmark. Beside each bookmark stand the arrows that move it up or down the list, as in Kasual Desktop's own list of libraries (the focus follows the moved bookmark), and a bin; A arms the bin, a second A within three seconds removes the bookmark. Behind the list hangs Kasual Desktop's wallpaper as it looked when the tile was started (one frame of an animated one): Kasual Desktop saves it as a JPEG small enough for a native message (`src/infrastructure/common/qt/ui/wallpaper_snapshot.py`) and names it in `KASUAL_DESKTOP_WALLPAPER`, the bridge sends the picture, and only the bookmarks page gets it. `web.sh` with no address starts the kiosk on that page: Firefox opens a black `data:` page, and the bridge then sends `showBookmarks` instead of `homePage`. Not `about:blank`: on a blank first page Firefox puts the keyboard focus in its (hidden) address bar, so the arrow keys would not reach the page until Escape.

Firefox's own error pages (no such host, no secure connection, a server that does not answer) are out of reach of the extension, so the pad would be stuck on them. The background script watches the top frame's navigation errors (`webNavigation`, `src/background/net_errors.js`) and, once Firefox has put its error page in the history, replaces it with an extension page (`src/net_error/`): what went wrong, the address, and Try again, Back, Bookmarks, plus Open without encryption when an `https` address failed for another reason than an unknown host. A certificate Firefox does not trust cannot be accepted from there; the only way past it is the plain `http` address, where the server offers one. An address typed without a scheme goes to `https` first; when that fails for another reason than an unknown host, the tab goes straight to `http`, as Firefox's own address bar does (`pi.hole/admin`).

Firefox's offer to remember a password is part of the browser, out of reach of the extension, and does not take the focus. So once a password typed into a page is sent off (its form is submitted, the page goes away, or the field disappears, as in a single-page login like Home Assistant's; `src/password_watch.js`), the top frame asks the same question with the pad (`src/password_question.js`), with the buttons ✔ Yes and ✘ No, like Kasual Desktop's own confirmation: left and right pick one, A answers with it, B answers No (Save or Not now in Firefox). The question takes the keyboard focus when it opens, so the keys answer it too, even when a login form in a frame held the focus. The page may take the focus back at any moment (Apple TV focuses its code entry in its sign-in frame right then), so while the question is open the top frame keeps the pad even over a focused frame, and a frame that gets a key without holding the pad relays it to the top frame through the background script (`src/background/frame_keys.js`); a page cannot forge such a relay. The other way too: inside a dialog a frame is a focus target, and with the focus on it the frame holds the pad and the top frame passes it the keys that land in the top document, since a dialog's focus trap may keep the real focus on its own buttons (Apple TV keeps it on Close). Granted the pad, a frame takes the keyboard focus itself where the page lets it, so typed text lands in its fields, and B with nothing to cancel in a frame closes the dialog around it. Answered, it gives the focus back to where it was (the sign-in frame of Apple TV goes on to a code). A password field that is only hidden, not removed (Apple TV hides its sign-in when it asks for a code), would leave Firefox with a dismissed doorhanger: just a key icon in the address bar, which the kiosk does not show and access keys do not reach. So the watch takes such a field out and puts it straight back in its place, the same element with its value; Firefox then sees it leave and shows the doorhanger in full. The answer goes to the bridge, which plugs in a short-lived virtual keyboard holding only Alt and the letters it is asked for (`apps/web/access_keys.py`), presses the doorhanger's access keys and unplugs it a second later (unplugged at once, it would take the keys the compositor has not read yet with it): Alt+S then Alt+U in English (Save, or Update for a changed password), Alt+Z then Alt+A in Polish, Alt+N for Not now; without the doorhanger those keys do nothing in the kiosk. The letters live in `_locales` (`firefoxRememberPasswordAccessKeys`, `firefoxNotNowAccessKeys`) and must follow Firefox's own translation. A password Firefox filled in itself and nobody changed (`:autofill`) is not asked about, as Firefox asks nothing then; a password typed by hand that Firefox already holds still gets the question, and either answer is harmless. `web.sh` lets Firefox fill saved passwords on plain `http` pages too (`signon.autofillForms.http`), where it would otherwise wait for a pick from its own drop-down, out of reach of the pad; that is where devices on the home network log in (`http://pi.hole/admin`).

The page is zoomed to a 1440 px CSS layout (`src/sites/web_layout.js`), so most sites show their desktop layout, large enough to read from the couch. A page that is wider than that (a minimum width) gets zoomed out to its own width, up to 2160 px. Holding the left stick down (L3, which Kasual Desktop passes on as `THUMBL`) turns the right stick into zoom, from 50% to 200% in steps: the 1440 px layout width is divided by the zoom, so a page zoomed in reflows to a narrower layout, often its mobile one, rather than spilling sideways. The level shows at the top for a moment and is remembered for the site (`storage.local`); a zoomed page is not widened to its content.

Not handled yet: pages where content scripts do not run (Firefox's own pages, network error pages, addons.mozilla.org), native `select` popups, cross-origin frames that do not take the focus themselves, tabs.

## Loading during development

1. Copy the feedback cues and generate `src/kasual_kit.js` (the hint bar's height from `lib/kasual_kit`) once: `make firefox-extension`. Run it again after changing `lib/kasual_kit/hint_bar_geometry.py`.
2. Start the kiosk profile without `--kiosk`:
   `firefox --no-remote --profile ~/.cache/kd-web-test https://www.netflix.com`
3. Open `about:debugging#/runtime/this-firefox`, choose "Load Temporary Add-on…" and pick `manifest.json`.
4. Go back to the Netflix tab and press F11.
5. After editing the code, press "Reload" next to the extension in `about:debugging` and reload the page.

A temporary add-on disappears when Firefox closes.

When Kasual Desktop is running, it grabs the physical pad and forwards it as `kasual-vpad`, but it also reacts to the pad in its own interface. Test either with Kasual Desktop closed or with Firefox launched from a Kasual Desktop tile.

## Permanent installation

`make stage` puts the extension, with its sounds, under `/usr/share/mozilla/extensions/{ec8030f7-c20a-464f-9b0e-13a3a9e97384}/`, the system scope of every Firefox profile. Fedora, Arch and Debian build their Firefox with add-ons accepted from there, unsigned ones too (`--allow-addon-sideload`, `--with-unsigned-addon-scopes=app,system`). Mozilla's own release builds ignore new add-ons in that directory, signed or not; they take one only from the profile's `extensions/` directory, and only signed through addons.mozilla.org (unlisted self-distribution is enough).

Being system-wide, the extension also runs on Netflix in an ordinary Firefox window. It zooms the page to the 1440 px TV layout only while the window is fullscreen. Until the zoom is in place the page stays behind a black cover, which then fades out, so nobody sees the layout change size; if the zoom never comes, the cover goes away by itself after a few seconds. The kiosk launcher keeps that zoom to its own tab; an ordinary Firefox applies it to every Netflix tab, as it does with any zoom chosen by hand. While fullscreen it also hides the mouse cursor and ignores mouse hover, so a nudged mouse cannot open title previews; clicks still work.

The Netflix and web browser tiles run `apps/web/web.sh`, which rewrites the profile's `user.js` (DRM, no first-run pages, sideloaded extensions enabled) and starts Firefox in kiosk mode. Each tile is an app of its own: Kasual Desktop names its window after the address it opens (`kasual-web-netflix-com`, `kasual-web` for the browser with no address; `src/domain/catalog/web_kiosk.py`) and hands that name to `web.sh` in `KASUAL_DESKTOP_WINDOW_CLASS`, so only the tile that was started shows as running. The name also picks the tile's own profile, `~/.local/share/kasual-desktop/web-profiles/<name>`, with its own logins, bookmarks and settings, so two tiles can run side by side. The browser takes over `vod-profile`, the profile all tiles shared before. Tiles still pointing at `apps/vod/vod.sh` run `apps/web/web.sh`.
