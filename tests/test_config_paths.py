"""Тесты конфига: служебные пути абсолютные и от корня проекта.

Регрессия: раньше CACHE_DIR/OUTPUT_DIR/LOG_FILE были относительными и
разрешались от текущей рабочей директории — запуск из другой папки
фрагментировал кэш (каждый CWD — свой cache/).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import config


def test_service_paths_are_absolute_under_project_root():
    for attr in ("CACHE_DIR", "OUTPUT_DIR", "LOG_FILE"):
        value = getattr(config, attr)
        assert Path(value).is_absolute(), f"{attr} должен быть абсолютным: {value}"
        assert str(Path(value)).startswith(str(config.PROJECT_ROOT)), (
            f"{attr} должен лежать в корне проекта: {value}"
        )


def test_abs_path_helper():
    assert config._abs_path("cache") == str(config.PROJECT_ROOT / "cache")
    # Абсолютный путь не меняется.
    abs_in = str(config.PROJECT_ROOT / "already_abs")
    assert config._abs_path(abs_in) == abs_in