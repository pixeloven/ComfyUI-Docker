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


@pytest.fixture(scope="session", autouse=True)
def safe_gate_first():
    """Run the publish gate before any test that could print a catalog value.

    A failing assertion in these tests prints the values it compares, and a
    value the gate exists to refuse must not reach a public log that way. The
    gate's messages carry positions only, so a failure stops here with those.
    """
    import gate

    found, _ = gate.problems(REPO)
    if found:
        pytest.exit("publish gate failed before the catalog tests ran:\n" + "\n".join(found), returncode=1)
