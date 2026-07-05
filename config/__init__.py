# config/__init__.py
"""도메인별 config 모듈을 한 namespace 로 re-export.
새 코드는 `from config.physics import MAX_SPEED` 같이 명시적으로 import 권장.
기존 코드의 `from config import X` 호환을 위해 모든 상수를 여기서 노출.
"""
from config.physics import *   # noqa: F401, F403
from config.reward import *    # noqa: F401, F403
from config.game import *      # noqa: F401, F403
from config.colors import *    # noqa: F401, F403
from config.ui import *        # noqa: F401, F403
