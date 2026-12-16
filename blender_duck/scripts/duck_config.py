# -*- coding: utf-8 -*-
"""Paths and global constants for the Streetwear Duck generator."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = {name: os.path.join(ROOT, name) for name in
        ("models", "textures", "renders", "animations", "exports", "scripts")}

# Make sure every output folder exists
for _d in DIRS.values():
    os.makedirs(_d, exist_ok=True)

FPS = 24
LOOK_FRAMES = 240          # 10 s loop for the gaze exploration animation
RENDER_W, RENDER_H = 1920, 1080
RENDER_PCT = 0.70          # character height as fraction of frame height
GAZE_YAW_RANGE = 0.80      # rad at gaze_yaw = 1.0
GAZE_PITCH_RANGE = 0.40    # rad at gaze_pitch = 1.0
