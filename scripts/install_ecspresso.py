"""Install a pinned, checksum-verified official binary; never touch AWS."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import platform
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def install() -> Path:
    manifest = json.loads((ROOT / "toolchain.json").read_text(encoding="utf-8"))
    machine = platform.machine().lower()
    if machine not in {"amd64", "x86_64"}:
        raise SystemExit("This installer supports Windows/Linux amd64 only.")
    operating_system = platform.system().lower()
    key = f"{operating_system}-amd64"
    if key not in manifest["artifacts"]:
        raise SystemExit("This installer supports Windows/Linux amd64 only.")
    item = manifest["artifacts"][key]
    version = manifest["ecspresso_version"]
    url = f"https://github.com/kayac/ecspresso/releases/download/v{version}/{item['archive']}"
    with urllib.request.urlopen(url, timeout=60) as response:
        archive = response.read()
    if hashlib.sha256(archive).hexdigest() != item["sha256"]:
        raise SystemExit("Official release archive checksum did not match toolchain.json.")
    executable = "ecspresso.exe" if operating_system == "windows" else "ecspresso"
    # Extract only the named executable, never arbitrary archive paths or links.
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        member = package.getmember(executable)
        if not member.isfile():
            raise SystemExit("Expected a regular executable in the release archive.")
        handle = package.extractfile(member)
        if handle is None:
            raise SystemExit("The executable could not be read.")
        binary = handle.read()
    destination = ROOT / ".tools" / executable
    destination.parent.mkdir(exist_ok=True)
    destination.write_bytes(binary)
    destination.chmod(0o755)
    print(f"Installed ecspresso {version}; official archive SHA256 matched ({key}).")
    return destination


if __name__ == "__main__":
    install()
