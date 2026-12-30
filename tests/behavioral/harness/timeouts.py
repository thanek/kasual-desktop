"""Every wait in the harness, in seconds — the knobs a slower machine turns.

Generous by design: a scenario that fails because Steam was still updating shaders
teaches nothing, and these runs are watched by a human anyway.
"""

TEST_API        = 5.0     # KD answering one question over its named pipe
HOME_VIEW       = 20.0    # KD's device scan finding the pad, then the Home view
WINDOW_SOURCE   = 5.0     # the compositor accepting the hook and sending the first stack
TILE_FOCUS      = 3.0     # one pad press moving the focus
TILE_SETTINGS   = 5.0     # the tile settings opening, closing, or repainting the tile
APP_START       = 30.0    # a bundled app coming up, and its own test API answering
THUMBNAIL       = 20.0    # a program of the desktop giving up on a file, and ours taking over
KIOSK_START     = 60.0    # Firefox on a fresh profile, and its extension taking the test page
STEAM_UI        = 120.0   # Steam starting up, up to its Big Picture page
STEAM_INTRO     = 8.0     # Big Picture's intro animation, during which a press only skips it
STEAM_TAKES_A_PRESS = 4.0  # Steam leaving the tile A was pressed on; a press during the intro is lost
STEAM_PAGE      = 20.0    # a page of Steam's UI animating in, and settling its focus
GAME_LAUNCH     = 90.0    # a warm Steam turning a launch into the game's first window; none by now means the request was dropped
GAME_FULLSCREEN = 300.0   # shader compilation lives here
HUD_ATTACHES    = 30.0
GAME_EXIT       = 60.0    # a game shutting its engine down after KD asked its window to close
HANDS_OFF       = 60.0    # the operator leaving the mouse and the keyboard alone
POPUP           = 5.0     # a notification becoming a popup
POPUP_EXPIRES   = 12.0    # an ordinary popup leaving on its own, its animation included
POPUP_STAYS     = 10.0    # a critical popup watched for leaving on its own
NOTIFICATIONS   = 5.0     # the notifications list opening, or closing
CEDE            = 15.0    # KD getting off the screen
LATE_FOCUS      = 60.0    # a focus that missed its deadline, watched for arriving at all
REMEDY          = 5.0     # a focus a remedy for its loss brings back
KEYBOARD_HANDOVER = 0.5   # the compositor moving the keyboard to a menu a person has just seen open
HOME_MENU       = 10.0    # the Home hold opening the menu over the game
STILL_ON_SCREEN = 4.0     # the game watched for leaving the screen under the menu
GAME_SETTLES    = 5.0     # a game that took the screen done juggling its windows
GAME_QUIET      = 1.5     # how long its window has to stay put to count as settled
FOCUS_LANDS     = 1.5     # a window that took the focus from the game receiving it
POINTER_SHOWS   = 15.0
POINTER_HIDES   = 30.0
EXIT            = 30.0    # a process, or KD, going away on the way out
