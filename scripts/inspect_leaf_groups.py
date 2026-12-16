
from pathlib import Path
from collections import Counter
import json
import hashlib

ROOT = Path.home() / "LeafLensAI"

FILES = [
    ROOT / "PlantVillage-Dataset/leaf-map.json",
    ROOT / "PlantVillage-Dataset/leaf_grouping/leaf-map.json",
]


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect(path):
    print("\n" + "=" * 65)
    print("FILE:", path)
    print("=" * 65)

    if not path.is_file():
        print("File not found.")
        return None

    data = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        print("Unexpected format:", type(data).__name__)
        return None

    value_types = Counter(type(v).__name__ for v in data.values())
    value_lengths = Counter(
        len(v) if isinstance(v, (list, dict, tuple)) else 1
        for v in data.values()
    )

    leaf_ids = Counter()
    label_counts = Counter()
    malformed = []

    for key, value in data.items():
        values = value if isinstance(value, list) else [value]

        for item in values:
            if not isinstance(item, str) or ":::" not in item:
                malformed.append((key, repr(item)))
                continue

            label, leaf_id = item.rsplit(":::", 1)
            label_counts[label] += 1
            leaf_ids[(label, leaf_id)] += 1

    print("Number of keys:", len(data))
    print("Value types:", dict(value_types))
    print("Value lengths:", dict(value_lengths))
    print("Unique class labels:", len(label_counts))
    print("Unique class/leaf-ID combinations:", len(leaf_ids))
    print("Malformed entries:", len(malformed))
    print("SHA256:", sha256(path))

    print("\nTop 15 labels:")
    for label, count in label_counts.most_common(15):
        print(f"{count:7,} | {label}")

    print("\nSample entries:")
    for key, value in list(data.items())[:12]:
        print(f"{key!r} -> {value!r}")

    if malformed:
        print("\nMalformed samples:")
        for item in malformed[:5]:
            print(item)

    return sha256(path)


def main():
    hashes = []

    for path in FILES:
        result = inspect(path)
        if result:
            hashes.append((path, result))

    if len(hashes) == 2:
        print("\nAre both files identical?", hashes[0][1] == hashes[1][1])


if __name__ == "__main__":
    main()

