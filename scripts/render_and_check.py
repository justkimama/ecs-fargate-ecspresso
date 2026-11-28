"""Render with the real pinned CLI in a credential-isolated environment."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from policy import validate_config, validate_definitions, validate_inputs

ROOT = Path(__file__).resolve().parents[1]


def render(binary: Path) -> tuple[dict, dict]:
    config = json.loads((ROOT / "ecspresso.json").read_text(encoding="utf-8"))
    validate_config(config)
    lab = json.loads((ROOT / "ecs/lab.json").read_text(encoding="utf-8"))
    validate_inputs(lab)
    # Do not inherit AWS profiles, web identity, container credentials, ecspresso
    # overrides, proxy settings, or the user's real home/config directory.
    environment = {key: value for key, value in os.environ.items()
                   if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
    with tempfile.TemporaryDirectory(prefix="ecspresso-offline-") as home:
        empty = Path(home) / "empty-aws-config"
        empty.write_text("", encoding="utf-8")
        environment.update({
            "HOME": home, "USERPROFILE": home,
            "AWS_CONFIG_FILE": str(empty), "AWS_SHARED_CREDENTIALS_FILE": str(empty),
            "AWS_EC2_METADATA_DISABLED": "true", "AWS_REGION": "ap-northeast-2",
        })

        def run(*arguments: str) -> str:
            result = subprocess.run([str(binary.resolve()), *arguments], cwd=ROOT, env=environment,
                                    capture_output=True, text=True, encoding="utf-8", check=True, timeout=30)
            return result.stdout

        expected = "ecspresso v" + (ROOT / ".ecspresso-version").read_text(encoding="utf-8").strip()
        if run("version").strip() != expected:
            raise ValueError("The ecspresso CLI version differs from the pinned toolchain.")
        task = json.loads(run("--config", "ecspresso.json", "render", "taskdef"))
        service = json.loads(run("--config", "ecspresso.json", "render", "servicedef"))
    validate_definitions(task, service, lab)
    return task, service


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    default = ROOT / ".tools" / ("ecspresso.exe" if os.name == "nt" else "ecspresso")
    parser.add_argument("--ecspresso", type=Path, default=default)
    args = parser.parse_args()
    task, service = render(args.ecspresso)
    output = ROOT / "build"
    output.mkdir(exist_ok=True)
    (output / "task-definition.json").write_text(json.dumps(task, indent=2) + "\n", encoding="utf-8")
    (output / "service-definition.json").write_text(json.dumps(service, indent=2) + "\n", encoding="utf-8")
    print("PASS: ecspresso 3.0.0 rendered both definitions; offline policy checks passed.")
    print("Preview: build/task-definition.json and build/service-definition.json; desiredCount=0.")


if __name__ == "__main__":
    main()
