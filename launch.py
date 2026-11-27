"""Start from the extracted project folder without machine-specific paths."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
try:
    from najda.web import main
except ModuleNotFoundError as error:
    raise SystemExit(f"Missing dependency: {error.name}. Run Setup-NAJDA.cmd first.") from error

if __name__ == "__main__":
    main(["--config-dir", str(ROOT / "config"), *sys.argv[1:]])
