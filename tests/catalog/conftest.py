import pathlib
import shutil
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))


@pytest.fixture
def tree(tmp_path):
    """A disposable copy of the published tree, which a test may corrupt."""
    for d in ("models", "locks"):
        shutil.copytree(REPO / d, tmp_path / d)
    for f in ("comfy.yaml", "comfy-lock.yaml"):
        shutil.copy(REPO / f, tmp_path / f)
    return tmp_path
