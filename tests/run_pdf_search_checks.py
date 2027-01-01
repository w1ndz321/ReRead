"""Run PDF search and existing offline checks without starting a server or browser."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="node", help="Path to an already installed Node executable")
    args = parser.parse_args()
    executable = shutil.which(args.node)
    if executable is None:
        parser.error("Node executable not found")
    node = Path(executable).resolve()
    python = (sys.executable, "-B")
    with tempfile.TemporaryDirectory(prefix=".pdf-checks-", dir=ROOT) as folder:
        scratch = Path(folder)
        project = scratch / "source"
        project.mkdir()
        for name in ("demo", "docs", "scripts", "starter", "tests", "web"):
            shutil.copytree(ROOT / name, project / name)
        shutil.copy2(ROOT / "LICENSE", project / "LICENSE")
        env = {"PATH": f"{node.parent}:/usr/bin:/bin", "TMPDIR": folder, "PYTHONDONTWRITEBYTECODE": "1"}

        def run(*command):
            subprocess.run(command, cwd=project, env=env, check=True)

        run(node, "tests/pdf_search.cjs")
        run(node, "tests/excerpts.cjs")
        for name in ("app.js", "locale.js", "library-ui.js", "excerpts.js", "pdf-search.js"):
            run(node, "--check", f"web/{name}")
        run(*python, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-q")
        run(*python, "scripts/kb.py", "validate")
        run(*python, "scripts/kb.py", "render", "--check")
        run(*python, "scripts/kb.py", "build", "--output", str(scratch / "site"))
        run(node, "tests/pdf_search_demo.cjs", str(scratch / "site"))


if __name__ == "__main__":
    main()
