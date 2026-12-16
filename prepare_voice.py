"""Install the pinned Russian Vosk model during build or source setup."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from urllib.error import URLError
from shutil import copyfileobj
import sys
from zipfile import ZipFile

NAME = "vosk-model-small-ru-0.22"
DIGEST = "961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4"


def install(source=None):
    root = Path(__file__).resolve().parent
    with TemporaryDirectory(dir=root) as temp:
        archive = Path(source) if source else root / (NAME + ".zip")
        if not source and not archive.is_file():
            if all((root / NAME / part).is_file() for part in ("am/final.mdl", "conf/model.conf", "graph/HCLr.fst")):
                print("Local Vosk model found.")
                return
            archive = Path(temp) / "model.zip"
            with urlopen(f"https://alphacephei.com/vosk/models/{NAME}.zip", timeout=30) as response:
                with archive.open("wb") as target:
                    copyfileobj(response, target)
        if sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Unexpected Vosk model checksum")
        with ZipFile(archive) as model:
            model.extractall(root)


if __name__ == "__main__":
    try:
        install(sys.argv[1] if len(sys.argv) > 1 else None)
    except (OSError, URLError, ValueError) as error:
        raise SystemExit(f"Vosk: {error}. Скопируйте {NAME}.zip в папку проекта и повторите команду. "
                         "Без микрофона можно запустить main.py сразу.")
