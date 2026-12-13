"""Install the pinned Russian Vosk model during build or source setup."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve
from zipfile import ZipFile

NAME = "vosk-model-small-ru-0.22"
DIGEST = "961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4"


def install():
    root = Path(__file__).resolve().parent
    with TemporaryDirectory(dir=root) as temp:
        archive = Path(temp) / "model.zip"
        urlretrieve(f"https://alphacephei.com/vosk/models/{NAME}.zip", archive)
        if sha256(archive.read_bytes()).hexdigest() != DIGEST:
            raise ValueError("Unexpected Vosk model checksum")
        with ZipFile(archive) as model:
            model.extractall(root)


if __name__ == "__main__":
    install()
