#Requires AutoHotkey v2.0
#SingleInstance Force
#NoTrayIcon

;===================================
; WoW duo: our Warrior's heal keys go to our Priest's window
;===================================
; We play our Warrior and our Priest in two game windows at once. The Priest's
; focus is the Warrior, and these keys in the Warrior's window heal it from the
; Priest's window.
;
; BayovCORE (bayovui Modules/Duo.lua) draws a small dot in each game window's
; top left corner: magenta on the Warrior while our Priest is in its group, and
; cyan on the Priest. We send keys only while the active window shows the
; magenta dot, so the Warrior played with any other second window keeps all its
; keys. They go to the window with the cyan dot, or to the other game window
; when only one is open and we can't see its dot (it's covered, say).
;
; A window in the background doesn't see that Shift or Ctrl is held. So the
; Warrior's Shift and Ctrl keys go as keys of their own, and on a Priest
; BayovCORE binds each one to the Priest's own key with that modifier: Insert
; is the Priest's Shift-2, Home its Shift-3, and so on. PgDn is the small heal
; at our focus, since the Priest's own Ctrl-3 is a raid mark.
;
; Scroll Lock turns it off and on, for typing in chat.

WOW := "ahk_exe Wow.exe"
LEAD_DOT := 0xFF00FF
PRIEST_DOT := 0x00FFFF
; HDR and colour filters move the colours a little.
TOLERANCE := 48

; Warrior key -> the key the Priest's window gets, and what it does there.
SENDS := Map(
    "1",   "1",       ; Renew
    "2",   "2",       ; Penance / Prayer of Mending
    "+2",  "Insert",  ; Flash Heal
    "3",   "3",       ; big heal
    "+3",  "Home",    ; medium heal
    "^3",  "PgDn",    ; small heal
    "4",   "4",       ; Power Word: Shield
    "+4",  "PgUp",    ; wand what our focus fights
    "+F7", "Delete",  ; Dispel Magic
    "+F12", "End",    ; drink
    "F11", "F11",     ; follow our focus
)

duo := false
priest := 0

; Does window `hwnd` show the dot of `color` in its top left corner? It has to
; be on screen there, since we read the screen's pixels.
HasDot(hwnd, color) {
    try {
        WinGetClientPos(&x, &y, , , hwnd)
    } catch {
        return false
    }
    return PixelSearch(&_, &_, x, y, x + 2, y + 2, color, TOLERANCE)
}

; Four times a second: are we in the Warrior's window with our Priest grouped,
; and which window is the Priest's?
Check() {
    global duo, priest
    active := WinActive(WOW)
    if !active || !HasDot(active, LEAD_DOT) {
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
        if HasDot(hwnd, PRIEST_DOT) {
            found := hwnd
            break
        }
    }
    if !found && others.Length = 1
        found := others[1]
    priest := found
    duo := found != 0
}

ToPriest(key) {
    ; {Blind} leaves Shift and Ctrl as they are, so the Warrior's window never
    ; sees them let go. The Priest binds each key with and without them.
    try ControlSend("{Blind}{" key "}", , "ahk_id " priest)
}

SendsTo(key) => (*) => ToPriest(key)

CoordMode("Pixel", "Screen")
SetTimer(Check, 250)
Check()

HotIf((*) => duo && WinActive(WOW))
for from, to in SENDS
    Hotkey(from, SendsTo(to))
HotIf()

#SuspendExempt
ScrollLock:: {
    Suspend()
    ToolTip(A_IsSuspended ? "Duo keys off" : "Duo keys on")
    SetTimer(() => ToolTip(), -1500)
}
#SuspendExempt False
