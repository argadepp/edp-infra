from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
INFRA_ROOT = (ROOT / "infrastructure").resolve()
SAFE_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def load_inventory() -> dict[str, Any]:
    path = ROOT / "infrastructure.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("infrastructure"), dict):
        raise ValueError("Expected a top-level 'infrastructure' mapping")
    return data["infrastructure"]


def resolve_entries():
    entries = []
    for env, regions in load_inventory().items():
        if not isinstance(regions, dict):
            raise ValueError(f"infrastructure.{env} must be a mapping")
        for region, deployments in regions.items():
            if not isinstance(deployments, dict):
                raise ValueError(f"infrastructure.{env}.{region} must be a mapping")
            for name, meta in deployments.items():
                if not isinstance(meta, dict):
                    raise ValueError(f"Metadata for {env}/{region}/{name} must be a mapping")
                required = ("cloudVenue", "cloudVenueEnv", "subscription", "tfaction")
                missing = [key for key in required if not meta.get(key)]
                if missing:
                    raise ValueError(f"{env}/{region}/{name}: missing {', '.join(missing)}")
                if str(meta["cloudVenue"]).lower() != "azure":
                    raise ValueError("This POC currently supports cloudVenue: azure only")
                if meta["cloudVenueEnv"] != env:
                    raise ValueError(f"{env}/{region}/{name}: cloudVenueEnv must equal environment")
                subscription = str(meta["subscription"])
                for part in (str(env), subscription, str(region), str(name)):
                    if not SAFE_SEGMENT.fullmatch(part):
                        raise ValueError(f"Unsafe path component: {part!r}")
                path = (INFRA_ROOT / str(env) / subscription / str(region) / str(name)).resolve()
                if INFRA_ROOT not in path.parents:
                    raise ValueError(f"Path escapes infrastructure/: {path}")
                for filename in ("main.tf", "terraform.tfvars", "backend.tf", "providers.tf"):
                    if not (path / filename).is_file():
                        raise FileNotFoundError(f"{filename} missing in {path.relative_to(ROOT)}")
                action = str(meta["tfaction"]).lower()
                if action not in ("plan", "apply"):
                    raise ValueError(f"Unsupported tfaction {action!r}")
                entries.append((path, action, str(env), subscription, str(region), str(name)))
    if not entries:
        raise ValueError("No deployment entries found")
    return entries


def run(command: list[str], cwd: Path):
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("validate", "plan", "apply"))
    parser.add_argument("--deployment")
    args = parser.parse_args()

    try:
        entries = resolve_entries()
        if args.deployment:
            entries = [item for item in entries if item[5] == args.deployment]
            if not entries:
                raise ValueError(f"Deployment {args.deployment!r} not found")

        if args.command == "apply" and os.getenv("EDP_ALLOW_APPLY") != "true":
            raise RuntimeError("Apply is disabled outside the protected deploy workflow")

        for path, action, env, subscription, region, name in entries:
            print(f"=== {args.command}: {env}/{subscription}/{region}/{name} (tfaction={action}) ===")

            if args.command == "validate":
                run(["terraform", "fmt", "-check"], path)
                run(["terraform", "init", "-backend=false", "-input=false"], path)
                run(["terraform", "validate"], path)
                continue

            if args.command == "plan":
                run(["terraform", "fmt", "-check"], path)
                run(["terraform", "init", "-input=false"], path)
                run(["terraform", "validate"], path)
                if action in ("plan", "apply"):
                    run([
                        "terraform", "plan", "-input=false",
                        "-lock-timeout=5m", "-out=tfplan"
                    ], path)
                continue

            # Apply only entries explicitly marked tfaction: apply.
            if action != "apply":
                print(f"Skipping {name}: tfaction is '{action}', not 'apply'.")
                continue

            plan_file = path / "tfplan"
            if not plan_file.is_file():
                raise FileNotFoundError(
                    f"Saved plan not found for {name}; run the plan command first"
                )
            run([
                "terraform", "init", "-input=false"
            ], path)
            run([
                "terraform", "apply", "-input=false", "-auto-approve",
                "-lock-timeout=5m", "tfplan"
            ], path)

        return 0
    except (OSError, ValueError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"EDP ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
