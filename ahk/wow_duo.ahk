#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

;===================================
; WoW duo: our Warrior's Alt keys go to our Priest's window
;===================================
; We play our Warrior and our Priest in two game windows at once, with the
; Priest's focus on the Warrior. On the Priest, Alt means our focus: Alt-Q is
; the big heal on the Warrior, Alt-F8 cures it, and Alt-R Smites what it fights.
; So in the Warrior's window, Alt with any of the Priest's keys is sent to the
; Priest's window as it is. The Warrior has no Alt binds of its own.
;
; The Warrior's damage keys (Q, E, R and T, plain or with Shift) also press the
; Priest's F9, which wands our focus's target. They still reach the Warrior.
; At most once every 2 seconds, and a wand press never stops a cast: the wand
; fires once the Priest is free.
;
; Alt-2 makes the Priest follow the Warrior, and stop again: 2 is the
; "# Follow" macro on every character, which focuses and follows our other
; account. The game has no command to stop following, only moving stops it.
; So while the Priest follows (the Warrior's dot is blue, the Priest's yellow),
; Alt-2 sends it a short step back instead. Its focus stays the Warrior either way.
;
; A few Warrior keys also press a Priest key of their own (FOLLOWS): Rend puts
; Shadow Word: Pain on the same mob. They still reach the Warrior.
;
; BayovCORE (bayovui Modules/Duo.lua) draws a small dot in each game window's
; top left corner: magenta on the Warrior while our Priest is in its group, and
; cyan on the Priest. We send keys only while the active window shows the
; magenta dot, so the Warrior played with any other second window keeps all its
; keys. They go to the window with the cyan dot, or to the other game window
; when only one is open and we can't see its dot (it's covered, say).
;
; The Priest's window doesn't see the Alt, Shift and Ctrl we hold on the
; Warrior: Alt-E from the Warrior cast Renew on the Priest itself, and
; Alt-Shift-E cast Renew and not Shield. So we send Alt, Shift and Ctrl down
; and up to it ourselves, as keys of their own, around each key.
;
; F22 switches between the game windows from anywhere, while a game runs. With
; one game window, F22 brings it up. With two, F22 in one of them brings up the
; other, and F22 outside the game brings up the one we were in last.
;
; Scroll Lock turns it all off and on, for typing in chat.

WOW := "ahk_exe Wow.exe"
LEAD_DOT := 0xFF00FF
PRIEST_DOT := 0x00FFFF
; The Priest's dot while it follows someone.
FOLLOW_DOT := 0xFFFF00
; The Warrior's dot while our Priest follows someone. With both games on one
; screen the Warrior's window covers the Priest's dot, so the Priest's game
; tells the Warrior's, whose dot is always on screen.
LEAD_FOLLOWED_DOT := 0x0000FF
; The Priest's key that steps back (the game's Move Backward), and how long
; we hold it. Any move stops a follow.
STEP_KEY := "s"
STEP_MS := 60
; How bright a dot's strongest colour has to be, from 0 to 255. A screen the
; dimming script darkens still shows the dot, only darker.
MIN_BRIGHT := 24

; The Priest's keys that Alt sends over. Not Z (Alt-Z hides the game's
; interface), F4 (Alt-F4 closes the game), Tab, Space or Escape.
KEYS := ["1", "2", "3", "4", "5", "6", "-", "=",
         "q", "e", "r", "t", "f", "g", "x", "c", "v", "b",
         "F1", "F2", "F3", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"]
; Each key goes plain, with Shift and with Ctrl.
MODS := ["", "+", "^"]

; The Warrior's damage keys that also wand, and the Priest key that wands.
WAND_TRIGGERS := ["q", "+q", "e", "+e", "r", "+r", "t", "+t"]
WAND_KEY := "F9"
WAND_EVERY_MS := 2000

; Warrior key -> the Priest keys it also presses, in Send's notation.
FOLLOWS := Map(
    "^r", ["^", "r"],  ; Rend -> Alt-Ctrl-R, Shadow Word: Pain on our focus's target
)

; The key that switches between game windows.
SWITCH_KEY := "F22"

duo := false
priest := 0
lastWand := 0
; The game window we were in last, for F22 pressed outside the game.
lastWow := 0

; Does window `hwnd` show the dot of `color` in its top left corner? It has to
; be on screen there, since we read the screen's pixels.
;
; We go by the colour's mix, not its brightness. dim_secondary_monitors.ahk
; darkens the screen we're not on, so the Priest's yellow read as a dark olive
; there and an exact match missed it. Magenta is red and blue, cyan is green
; and blue, yellow is red and green, each with the third one dark.
HasDot(hwnd, color) {
    try {
        WinGetClientPos(&x, &y, , , hwnd)
        pixel := PixelGetColor(x + 1, y + 1)
    } catch {
        return false
    }
    return DotKind(pixel) = DotKind(color)
}

; "m", "c" or "y" for a magenta, cyan or yellow pixel at any brightness, or "".
DotKind(rgb) {
    rgb := Integer(rgb)  ; PixelGetColor answers a "0xRRGGBB" string
    r := (rgb >> 16) & 0xFF, g := (rgb >> 8) & 0xFF, b := rgb & 0xFF
    top := Max(r, g, b)
    if top < MIN_BRIGHT
        return ""
    if b >= top * 0.6 && r <= top * 0.35 && g <= top * 0.35
        return "b"
    hi := top * 0.6, lo := top * 0.35
    if r >= hi && b >= hi && g <= lo
        return "m"
    if g >= hi && b >= hi && r <= lo
        return "c"
    if r >= hi && g >= hi && b <= lo
        return "y"
    return ""
}

; Four times a second: are we in the Warrior's window with our Priest grouped,
; and which window is the Priest's?
Check() {
    global duo, priest
    global lastWow
    active := WinActive(WOW)
    if active
        lastWow := active
    if !active || !(HasDot(active, LEAD_DOT) || HasDot(active, LEAD_FOLLOWED_DOT)) {
        duo := false
        return
    }
    others := []
    for hwnd in WinGetList(WOW) {
        if hwnd != active
            others.Push(hwnd)
    }
    found := 0
    for hwnd in others {
        if HasDot(hwnd, PRIEST_DOT) || HasDot(hwnd, FOLLOW_DOT) {
            found := hwnd
            break
        }
    }
    if !found && others.Length = 1
        found := others[1]
    priest := found
    duo := found != 0
}

; Sends `keys` (in Send's notation, like "!+{q}") to the Priest's window.
ToPriest(keys) {
    try ControlSend("{Blind}" keys, , "ahk_id " priest)
}

; Alt with `mods` ("", "+" for Shift, "^" for Ctrl) and `key`, in Send's
; notation. Each modifier goes down and up as a key of its own, since the
; Priest's window doesn't see the ones we hold.
AltKeys(mods, key) {
    downs := "{Alt down}", ups := "{Alt up}"
    if InStr(mods, "+") {
        downs .= "{Shift down}"
        ups := "{Shift up}" ups
    }
    if InStr(mods, "^") {
        downs .= "{Ctrl down}"
        ups := "{Ctrl up}" ups
    }
    return downs "{" key "}" ups
}

; A Warrior key that also presses a Priest key.
Follower(follow) => (*) => ToPriest(AltKeys(follow[1], follow[2]))

; Alt with a key: the same to the Priest, and nothing to the Warrior.
AltSender(mods, key) => (*) => ToPriest(AltKeys(mods, key))

; Alt-2: the Priest follows the Warrior, or stops when it already follows.
; The Warrior's blue dot says so, or the Priest's yellow one when it's on
; screen. When neither says so, we send 2.
;
; The step waits until we let go of Alt (a second at most). With Alt still
; held, the Priest's game took the S as Alt-S, which isn't Move Backward.
FollowToggle(*) {
    if HasDot(WinActive(WOW), LEAD_FOLLOWED_DOT) || HasDot(priest, FOLLOW_DOT) {
        KeyWait("Alt", "T1")
        try {
            ControlSend("{" STEP_KEY " down}", , "ahk_id " priest)
            Sleep(STEP_MS)
            ControlSend("{" STEP_KEY " up}", , "ahk_id " priest)
        }
        Tip("Priest stops following")
    } else {
        ToPriest(AltKeys("", "2"))
        Tip("Priest follows")
    }
}

; A short note by the mouse.
Tip(text) {
    ToolTip(text)
    SetTimer(() => ToolTip(), -1200)
}

; A Warrior damage key: it still reaches the Warrior, and the Priest wands.
Wand(*) {
    global lastWand
    if A_TickCount - lastWand < WAND_EVERY_MS
        return
    lastWand := A_TickCount
    ToPriest("{" WAND_KEY "}")
}

; F22: the other game window, or the one we were in last.
SwitchWow(*) {
    global lastWow
    wows := WinGetList(WOW)
    if wows.Length = 0
        return
    active := WinActive(WOW)
    target := 0
    if active {
        for hwnd in wows {
            if hwnd != active {
                target := hwnd
                break
            }
        }
    } else if lastWow && WinExist("ahk_id " lastWow) {
        target := lastWow
    } else {
        target := wows[1]
    }
    if !target
        return
    WinActivate("ahk_id " target)
    lastWow := target
}

CoordMode("Pixel", "Screen")
SetTimer(Check, 250)
Check()

HotIf((*) => duo && WinActive(WOW))
for key in KEYS {
    for mods in MODS
        Hotkey("!" mods key, AltSender(mods, key))
}
Hotkey("!2", FollowToggle)
for key in WAND_TRIGGERS
    Hotkey("~" key, Wand)
for key, keys in FOLLOWS
    Hotkey("~" key, Follower(keys))
HotIf()

HotIf((*) => WinExist(WOW))
Hotkey("$" SWITCH_KEY, SwitchWow)
HotIf()

#SuspendExempt
ScrollLock:: {
    Suspend()
    ToolTip(A_IsSuspended ? "Duo keys off" : "Duo keys on")
    SetTimer(() => ToolTip(), -1500)
}
#SuspendExempt False
