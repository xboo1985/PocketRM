#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate mkxp-z keybindings.mkxp<ver> for PocketRM handhelds.

Binary layout (little endian, from engine/src/input/keybindings.h/.cpp):
  Header: formVer(u32)=3, rgssVer(u32), count(u32)
  Entry : src.type(i32), src.d.a(i32), src.d.b(i32), target(i32)   # 16 bytes
    src.type: 1=Key(scancode), 2=CButton(SDL_GameControllerButton),
              3=CAxis(axis, dir 0=Neg/1=Pos)

Starts from mkxp-z default bindings and adds handheld function keys:
  SELECT -> Input::Ctrl + Input::Shift (fast text skip / SHIFT+confirm trade)
  START  -> Input::F8  (auto save / settings menu)
  F      -> Input::F5  (screenshot)
"""

import os
import struct
import sys

FORM_VER = 3

# Input::ButtonCode (engine/src/input/input.h)
DOWN, LEFT, RIGHT, UP = 2, 4, 6, 8
A, B, C, X, Y, Z, L, R = 11, 12, 13, 14, 15, 16, 17, 18
SHIFT, CTRL, ALT = 21, 22, 23
F5, F6, F7, F8, F9 = 25, 26, 27, 28, 29

# SDL_Scancode (SDL_scancode.h)
SC_LEFT, SC_RIGHT, SC_UP, SC_DOWN = 80, 79, 82, 81
SC_SPACE, SC_RETURN, SC_ESCAPE = 44, 40, 41
SC_KP_0, SC_LSHIFT = 98, 225
SC_X, SC_D, SC_Q, SC_W, SC_A, SC_S, SC_Z, SC_C = 27, 7, 20, 26, 4, 22, 29, 6

# SDL_GameControllerButton (verified on RG DS Plus libSDL2)
BTN_A, BTN_B, BTN_X, BTN_Y = 0, 1, 2, 3
BTN_BACK, BTN_GUIDE, BTN_START = 4, 5, 6
BTN_LEFTSTICK, BTN_RIGHTSTICK = 7, 8
BTN_LEFTSHOULDER, BTN_RIGHTSHOULDER = 9, 10
BTN_DPAD_UP, BTN_DPAD_DOWN, BTN_DPAD_LEFT, BTN_DPAD_RIGHT = 11, 12, 13, 14

AXIS_LEFTX, AXIS_LEFTY = 0, 1
NEG, POS = 0, 1


def build(rgss_ver):
    e = []

    def key(sc, target):
        e.append((1, sc, 0, target))

    def btn(b, target):
        e.append((2, b, 0, target))

    def axis(a, d, target):
        e.append((3, a, d, target))

    # Common keyboard defaults
    for sc, t in (
        (SC_LEFT, LEFT), (SC_RIGHT, RIGHT), (SC_UP, UP), (SC_DOWN, DOWN),
        (SC_SPACE, C), (SC_RETURN, C), (SC_ESCAPE, B), (SC_KP_0, B),
        (SC_LSHIFT, A), (SC_X, B), (SC_D, Z), (SC_Q, L),
        (SC_W, R), (SC_A, X), (SC_S, Y),
    ):
        key(sc, t)

    if rgss_ver == 1:
        key(SC_Z, A)
        key(SC_C, C)
    else:
        key(SC_Z, C)

    # Gamepad defaults
    for b, t in (
        (BTN_X, A), (BTN_B, B), (BTN_A, C), (BTN_Y, X),
        (BTN_LEFTSTICK, Y), (BTN_RIGHTSTICK, Z),
        (BTN_LEFTSHOULDER, L), (BTN_RIGHTSHOULDER, R),
        (BTN_DPAD_UP, UP), (BTN_DPAD_DOWN, DOWN),
        (BTN_DPAD_LEFT, LEFT), (BTN_DPAD_RIGHT, RIGHT),
    ):
        btn(b, t)

    axis(AXIS_LEFTX, NEG, LEFT)
    axis(AXIS_LEFTX, POS, RIGHT)
    axis(AXIS_LEFTY, NEG, UP)
    axis(AXIS_LEFTY, POS, DOWN)

    # PocketRM handheld function-key additions
    btn(BTN_BACK, CTRL)   # SELECT: fast-forward text
    btn(BTN_BACK, SHIFT)  # SELECT + A: quick trade (SHIFT + confirm)
    btn(BTN_START, F8)    # START: auto save / settings menu
    btn(BTN_GUIDE, F5)    # F: screenshot

    return struct.pack("<III", FORM_VER, rgss_ver, len(e)) + b"".join(
        struct.pack("<iiii", *entry) for entry in e
    )


def main(argv):
    if len(argv) < 3:
        sys.stderr.write("usage: gen-keybindings.py OUT rgssVer\n")
        return 2
    out, ver = argv[1], int(argv[2])
    data = build(ver)
    d = os.path.dirname(out)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
