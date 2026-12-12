#!/usr/bin/env python3
"""Decide what CI has to build: newest upstream tag per target, minus targets whose release already carries the current
patch hash. Writes the job matrix (one entry per ABI / platform) and the tags to $GITHUB_OUTPUT."""
import hashlib, json, os, pathlib, subprocess as sp
import nano

HERE = os.path.dirname(os.path.abspath(__file__))
PATCH_FILES = (
    "nano.py", "android_version.py", "sdk_cache.py", "signing.py", "build_targets.py",
    "build_utils.py", "brand.py", "brand_browser.py", "brand_android.py", "brand_about.py",
    "brand_images.py", "ext.py", "release.py", "fingerprint.txt",
)
UBU = "ubuntu-latest"
MATRIX = {  # target: [(job id, runner, extra matrix keys)]
    "android": [("arm64-v8a", UBU, {"abi": "arm64-v8a"})],
    "browser": [("browser", UBU, {})],
    "desktop": [("windows-x64", "windows-latest", {}), ("macos-arm64", "macos-latest", {}),
                ("macos-x64", "macos-15-intel", {}), ("linux-x64", UBU, {})],
}


def patch_hash():
    """Hash the exact build logic used in release notes and skip decisions."""
    return hashlib.sha1(
        b"".join(
            pathlib.Path(HERE, name).read_bytes().replace(b"\r\n", b"\n")
            for name in PATCH_FILES
        )
    ).hexdigest()[:7]


def main():
    ph = patch_hash()
    include, tags = [], {}
    requested = os.environ.get("BUILD_TARGET", "android")
    if requested not in MATRIX:
        raise SystemExit(f"Unsupported build target: {requested}")
    for target, jobs in MATRIX.items():
        if target != requested:
            continue
        tag = os.environ.get("OVERRIDE_TAG") or nano.latest(target)
        info = sp.run(
            ["gh", "release", "view", tag, "--json", "assets,body"],
            capture_output=True,
            text=True,
        ).stdout
        try:
            rel = json.loads(info)
            body, assets = rel.get("body", ""), [a.get("name", "") for a in rel.get("assets", [])]
        except Exception:
            body, assets = info, []
        has_patch = f"patches {ph}" in body
        force = os.environ.get("FORCE_BUILD") == "true"
        required = {"android": (".apk", "-source.tar.gz", "SHA256SUMS"),
                    "browser": ("-dist-chrome.zip", "-dist-firefox.zip", "-source.tar.gz", "SHA256SUMS")}
        complete = all(any(name.endswith(suffix) for name in assets) for suffix in required.get(target, ()))
        if target != "desktop" and has_patch and complete and not force:
            print(f"{target} {tag}: already built")
            continue
        filtered = []
        for id_, runner, extra in jobs:
            if target == "desktop":
                val = os.environ.get(f"BUILD_{id_.upper().replace('-', '_')}")
                if val is not None and val.lower() not in ("true", "1", "yes"):
                    continue
                if has_patch and not force and any(id_ in name for name in assets):
                    print(f"{target} {id_} {tag}: already built")
                    continue
            filtered.append((id_, runner, extra))
        if not filtered:
            print(f"{target} {tag}: all requested platforms built")
            continue
        tags[target] = {"tag": tag, "ph": ph}
        has_source = any("source.tar.gz" in name for name in assets) and not force
        for id_, runner, extra in filtered:
            source_flag = "1" if not has_source else "0"
            has_source = True
            include.append({
                "target": target,
                "id": id_,
                "os": runner,
                "platform": id_ if target == "desktop" else "",
                "source": source_flag,
                **extra,
            })
    out = os.environ.get("GITHUB_OUTPUT")
    lines = {
        "matrix": json.dumps({"include": include}),
        "tags": json.dumps(tags),
        "any": "1" if include else "0",
    }
    print(json.dumps(lines, indent=1))
    if out:
        with open(out, "a") as stream:
            stream.write("".join(f"{key}={value}\n" for key, value in lines.items()))


if __name__ == "__main__":
    main()
