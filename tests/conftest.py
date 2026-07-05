# tests/conftest.py
"""pytest 가 프로젝트 루트를 import path 에 두도록.
또한 pygame 이 display 없이도 동작하게 SDL videodriver=dummy."""
import os
import sys

# 프로젝트 루트를 path 에 (tests 가 sub-dir 이므로 한 단계 위)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Headless pygame
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
