# modes/__init__.py
from modes.manual import play_manual
from modes.train import train_ai
from modes.test_mode import test_ai
from modes.competition import play_competition


DISPATCH = {
    "manual":      play_manual,
    "train":       train_ai,
    "test":        test_ai,
    "competition": play_competition,
}
