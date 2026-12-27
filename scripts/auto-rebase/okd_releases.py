#!/usr/bin/env python3
"""Find stable OKD releases and source-matched ARM64 payloads."""

import argparse
import datetime
import json
import re
import shlex
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AMD64_CONTROLLER = "https://origin-release.ci.openshift.org"
ARM64_CONTROLLER = "https://arm64.origin.releases.ci.openshift.org"
STABLE_STREAM = "5-scos-stable"
VERSION = re.compile(r"^5\.(\d+)\.(\d+)-okd-scos\.(\d+)$")
NIGHTLY = re.compile(r"^5\.(\d+)\.0-0\.okd-scos-nightly(-arm64)?-(\d{4}-\d{2}-\d{2}-\d{6})$")


def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return json.load(response)


def supported_releases(tags):
    latest = {}
    for tag in tags:
        match = VERSION.fullmatch(tag.get("name", ""))
        if tag.get("phase") != "Accepted" or not match:
            continue
        minor, patch, build = map(int, match.groups())
        if minor not in latest or (patch, build) > latest[minor][0]:
            latest[minor] = ((patch, build), tag)
    odd = max((minor for minor in latest if minor % 2), default=None)
    return [latest[minor][1] for minor in sorted(latest)
            if minor % 2 == 0 or minor == odd]


def nightly_time(name, minor, arm64):
    match = NIGHTLY.fullmatch(name)
    if not match or int(match.group(1)) != minor or bool(match.group(2)) != arm64:
        return None
    return datetime.datetime.strptime(match.group(3), "%Y-%m-%d-%H%M%S")


def required_components(root):
    assets = json.loads((root / "assets/release/release-x86_64.json").read_text())
    names = set(assets["images"])
    script = (root / "scripts/auto-rebase/rebase.sh").read_text()
    for variable in ("EMBEDDED_COMPONENTS", "EMBEDDED_COMPONENT_OPERATORS", "LOADED_COMPONENTS"):
        match = re.search(rf'^{variable}="([^"]+)"$', script, re.MULTILINE)
        if not match:
            raise ValueError(f"Cannot find {variable} in rebase.sh")
        names.update(shlex.split(match.group(1)))
    return names


def source_map(release):
    result = {}
    for tag in release["references"]["spec"]["tags"]:
        annotations = tag.get("annotations", {})
        result[tag["name"]] = (
            annotations.get("io.openshift.build.source-location"),
            annotations.get("io.openshift.build.commit.id"),
        )
    return result


def component_mismatches(amd64, arm64, required):
    left, right = source_map(amd64), source_map(arm64)
    mismatches = []
    for name in sorted(required):
        # LVMS is not part of the release payload and is rebased separately.
        if name == "lvms_operator" and name not in left:
            continue
        if name not in left or not all(left[name]) or right.get(name) != left[name]:
            mismatches.append(name)
    return mismatches


def release_info(pullspec):
    output = subprocess.run(
        ["oc", "adm", "release", "info", pullspec, "-o", "json"],
        check=True, stdout=subprocess.PIPE, text=True,
    )
    return json.loads(output.stdout)


def match_arm64(stable, get=get_json, inspect=release_info, required=None):
    name = stable["name"]
    minor = int(VERSION.fullmatch(name).group(1))
    detail = get(f"{AMD64_CONTROLLER}/api/v1/releasestream/{STABLE_STREAM}/release/{name}")
    promoted = detail.get("changeLogJson", {}).get("to", {}).get("promotedFrom", "")
    promoted_name = promoted.rsplit(":", 1)[-1]
    timestamp = nightly_time(promoted_name, minor, False)
    if timestamp is None:
        raise ValueError(f"{name}: no valid promoted amd64 nightly")

    stream = f"5.{minor}.0-0.okd-scos-nightly-arm64"
    tags = get(f"{ARM64_CONTROLLER}/api/v1/releasestream/{stream}/tags")["tags"]
    candidates = []
    for tag in tags:
        date = nightly_time(tag.get("name", ""), minor, True)
        if tag.get("phase") == "Accepted" and date is not None:
            seconds = abs((date - timestamp).total_seconds())
            if seconds <= 300:
                candidates.append((seconds, tag["name"], tag["pullSpec"]))
    if not candidates:
        raise ValueError(f"{name}: no accepted ARM64 nightly from the promoted build cycle")
    amd64 = inspect(stable["pullSpec"])
    matches = []
    for seconds, candidate, pullspec in sorted(candidates):
        mismatches = component_mismatches(amd64, inspect(pullspec), required)
        if not mismatches:
            matches.append((seconds, candidate, pullspec))
        else:
            print(f"{candidate}: mismatched components: {', '.join(mismatches)}", file=sys.stderr)
    if not matches:
        raise ValueError(f"{name}: no ARM64 candidate matches all required component revisions")
    if len(matches) > 1 and matches[0][0] == matches[1][0]:
        raise ValueError(f"{name}: ambiguous ARM64 payloads")
    return matches[0][2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stable-only", action="store_true")
    parser.add_argument("--version")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    tags = get_json(f"{AMD64_CONTROLLER}/api/v1/releasestream/{STABLE_STREAM}/tags")["tags"]
    releases = supported_releases(tags)
    if not releases:
        raise ValueError("No accepted OKD 5 stable releases found")
    if args.version:
        releases = [release for release in releases if release["name"] == args.version]
        if not releases:
            raise ValueError(f"{args.version}: not the latest supported stable release")
    if args.stable_only:
        print(json.dumps(releases, indent=2))
        return
    required = required_components(args.root)
    result = []
    for release in releases:
        arm64 = match_arm64(release, required=required)
        result.append({"version": release["name"], "amd64": release["pullSpec"], "arm64": arm64})
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
