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
UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def load_config() -> dict[str, Any]:
    data = yaml.safe_load((ROOT / "infrastructure.yaml").read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise TypeError("infrastructure.yaml must contain a YAML mapping")
    subscriptions = data.get("subscriptions")
    infrastructure = data.get("infrastructure")
    if not isinstance(subscriptions, dict) or not subscriptions:
        raise ValueError("Expected a top-level, non-empty 'subscriptions' mapping")
    if not isinstance(infrastructure, dict) or not infrastructure:
        raise ValueError("Expected a top-level, non-empty 'infrastructure' mapping")
    for alias, subscription_id in subscriptions.items():
        if not SAFE_SEGMENT.fullmatch(str(alias)):
            raise ValueError(f"Unsafe subscription alias: {alias!r}")
        if not UUID_PATTERN.fullmatch(str(subscription_id)):
            raise ValueError(
                f"Subscription {alias!r} must map to a valid Azure subscription UUID"
            )
    return data


def resolve_entries():
    config = load_config()
    subscriptions = config["subscriptions"]
    entries = []
    for env, regions in config["infrastructure"].items():
        if not isinstance(regions, dict):
            raise TypeError(f"infrastructure.{env} must be a mapping")
        for region, deployments in regions.items():
            if not isinstance(deployments, dict):
                raise TypeError(f"infrastructure.{env}.{region} must be a mapping")
            for name, meta in deployments.items():
                if not isinstance(meta, dict):
                    raise TypeError(
                        f"Metadata for {env}/{region}/{name} must be a mapping"
                    )
                required = ("cloudVenue", "cloudVenueEnv", "subscription", "tfaction")
                missing = [key for key in required if not meta.get(key)]
                if missing:
                    raise ValueError(
                        f"{env}/{region}/{name}: missing {', '.join(missing)}"
                    )
                if str(meta["cloudVenue"]).lower() != "azure":
                    raise ValueError(
                        "This version currently supports cloudVenue: azure only"
                    )
                if meta["cloudVenueEnv"] != env:
                    raise ValueError(
                        f"{env}/{region}/{name}: cloudVenueEnv must equal environment"
                    )

                alias = str(meta["subscription"])
                if alias not in subscriptions:
                    raise ValueError(
                        f"{env}/{region}/{name}: unknown subscription alias {alias!r}; "
                        "add it to the top-level subscriptions mapping"
                    )
                subscription_id = str(subscriptions[alias])
                for part in (str(env), alias, str(region), str(name)):
                    if not SAFE_SEGMENT.fullmatch(part):
                        raise ValueError(f"Unsafe path component: {part!r}")

                path = (
                    INFRA_ROOT / str(env) / alias / str(region) / str(name)
                ).resolve()
                if INFRA_ROOT not in path.parents:
                    raise ValueError(f"Path escapes infrastructure/: {path}")
                for filename in (
                    "main.tf",
                    "terraform.tfvars",
                    "backend.tf",
                    "providers.tf",
                ):
                    if not (path / filename).is_file():
                        raise FileNotFoundError(
                            f"{filename} missing in {path.relative_to(ROOT)}"
                        )
                action = str(meta["tfaction"]).lower()
                if action not in ("plan", "apply", "destroy"):
                    raise ValueError(f"Unsupported tfaction {action!r}")
                entries.append(
                    (
                        path,
                        action,
                        str(env),
                        alias,
                        subscription_id,
                        str(region),
                        str(name),
                    )
                )
    return entries


def run(command: list[str], cwd: Path, subscription_id: str | None = None):
    print("+", " ".join(command), flush=True)
    child_env = os.environ.copy()
    if subscription_id:
        # ARM_SUBSCRIPTION_ID remains the subscription hosting the shared Terraform state.
        child_env["TF_VAR_subscription_id"] = subscription_id
    subprocess.run(command, cwd=cwd, env=child_env, check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("validate", "plan", "apply"))
    parser.add_argument("--deployment")
    args = parser.parse_args()

    try:
        entries = resolve_entries()
        if args.deployment:
            entries = [item for item in entries if item[6] == args.deployment]
            if not entries:
                raise ValueError(f"Deployment {args.deployment!r} not found")

        if args.command == "apply":
            actions = {item[1] for item in entries}
            if "destroy" in actions and os.getenv("EDP_ALLOW_DESTROY") != "true":
                raise RuntimeError(
                    "Destroy is disabled: protected destroy approval is required"
                )
            if "apply" in actions and os.getenv("EDP_ALLOW_APPLY") != "true":
                raise RuntimeError(
                    "Apply is disabled outside the protected deploy workflow"
                )

        for path, action, env, alias, subscription_id, region, name in entries:
            print(
                f"=== {args.command}: {env}/{alias}/{region}/{name} "
                f"(subscription={subscription_id}, tfaction={action}) ==="
            )

            if args.command == "validate":
                run(["terraform", "fmt", "-check"], path)
                run(["terraform", "init", "-backend=false", "-input=false"], path)
                run(["terraform", "validate"], path)
                continue

            if args.command == "plan":
                run(["terraform", "fmt", "-check"], path)
                run(["terraform", "init", "-input=false"], path)
                run(["terraform", "validate"], path, subscription_id)
                plan_command = [
                    "terraform",
                    "plan",
                    "-input=false",
                    "-lock-timeout=5m",
                    "-out=tfplan",
                ]
                if action == "destroy":
                    plan_command.insert(2, "-destroy")
                run(plan_command, path, subscription_id)
                continue

            plan_file = path / "tfplan"
            lock_file = path / ".terraform.lock.hcl"
            if not lock_file.is_file():
                raise FileNotFoundError(
                    f"Provider lock file not found for {name}; the plan artifact must include .terraform.lock.hcl"
                )
            run(["terraform", "init", "-input=false"], path, subscription_id)
            if not plan_file.is_file():
                raise FileNotFoundError(
                    f"Saved plan not found for {name}; run the plan command first"
                )
            run(
                ["terraform", "apply", "-input=false", "-lock-timeout=5m", "tfplan"],
                path,
                subscription_id,
            )

        return 0
    except (
        OSError,
        TypeError,
        ValueError,
        subprocess.CalledProcessError,
        RuntimeError,
    ) as exc:
        print(f"EDP ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
