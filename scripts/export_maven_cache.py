"""Export a project-scoped Gradle cache into a usable offline Maven repository."""
import hashlib, json, pathlib, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]
source = ROOT / ".tools/gradle-cache/caches/modules-2/files-2.1"
target = ROOT / ".tools/local-maven"
target.mkdir(parents=True, exist_ok=True)
count = 0
for file in source.glob("*/*/*/*/*"):
    if not file.is_file():
        continue
    group, name, version, digest, filename = file.relative_to(source).parts
    destination = target / pathlib.Path(*group.split(".")) / name / version / filename
    if destination.exists():
        continue
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(file, destination)
    count += 1
sdk = ROOT / ".tools/sdk-maven"
if sdk.exists():
    shutil.copytree(sdk, target, dirs_exist_ok=True)
for module in target.rglob("*.module"):
    metadata = json.loads(module.read_text(encoding="utf-8"))
    for variant in metadata.get("variants", []):
        for artifact in variant.get("files", []):
            original = (module.parent / artifact["name"]).resolve()
            destination = (module.parent / artifact.get("url", artifact["name"])).resolve()
            if not original.is_relative_to(target) or not destination.is_relative_to(target):
                raise ValueError("Unsafe Maven artifact path")
            if original.is_file() and not destination.exists():
                if artifact.get("sha256") and hashlib.sha256(original.read_bytes()).hexdigest() != artifact["sha256"]:
                    raise ValueError("Cached Maven artifact checksum mismatch")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, destination)
print(f"Exported {count} dependency files to {target}")
