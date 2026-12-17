"""Fetch the manufacturer's STEP only when explicitly requested."""

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

URL = "https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008311-DS-1-Pico-R3-step.zip"
SHA256 = "ea5c693afee3de73e9fcaab1892a5ed44bf789438b9b1e5906e9c4f9859cab8b"


def main():
    path = Path(__file__).resolve().parents[1] / "target/pico.step"
    if path.exists():
        if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
            raise ValueError(
                f"Existing file differs from the expected Pico R3 model: {path}"
            )
    else:
        with urllib.request.urlopen(URL, timeout=45) as response:
            data = response.read(2_000_000)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if archive.getinfo("Pico-R3.step").file_size != 1721174:
                raise ValueError("Unexpected STEP size")
            model = archive.read("Pico-R3.step")
        if hashlib.sha256(model).hexdigest() != SHA256:
            raise ValueError("Pico STEP checksum mismatch")
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as output:
            output.write(model)
    print(path)


if __name__ == "__main__":
    main()
