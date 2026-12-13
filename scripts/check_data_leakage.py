from pathlib import Path
from collections import defaultdict
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "RDD_SPLIT"

OUTPUT = ROOT / "reports" / "dataset_audit"
OUTPUT.mkdir(parents=True, exist_ok=True)

hashes = defaultdict(list)
extensions = {".jpg", ".jpeg", ".png"}

print("===== DATA LEAKAGE DETECTION =====")


def calculate_hash(path):

    sha = hashlib.sha256()

    with open(path, "rb") as file:

        while chunk := file.read(1024 * 1024):
            sha.update(chunk)

    return sha.hexdigest()


for split in ["train", "val", "test"]:

    image_dir = DATASET / split / "images"

    images = [
        p for p in image_dir.iterdir()
        if p.suffix.lower() in extensions
    ]

    print(f"\nScanning {split}: {len(images)} images")

    for index, image_path in enumerate(images, 1):

        image_hash = calculate_hash(image_path)

        hashes[image_hash].append({
            "split": split,
            "file": str(image_path)
        })

        if index % 5000 == 0:
            print(f"Processed {index}/{len(images)}")


cross_split_duplicates = []
within_split_duplicates = []

for image_hash, files in hashes.items():

    if len(files) < 2:
        continue

    splits = {item["split"] for item in files}

    if len(splits) > 1:

        cross_split_duplicates.append(files)

    else:

        within_split_duplicates.append(files)


report = {
    "unique_image_hashes": len(hashes),
    "cross_split_duplicate_groups": len(
        cross_split_duplicates
    ),
    "within_split_duplicate_groups": len(
        within_split_duplicates
    ),
    "cross_split_duplicates": cross_split_duplicates,
    "within_split_duplicates": within_split_duplicates
}

with open(OUTPUT / "leakage_report.json", "w") as file:
    json.dump(report, file, indent=4)


print("\n===== FINAL LEAKAGE REPORT =====")

print("Unique image hashes:", len(hashes))

print(
    "Cross-split duplicate groups:",
    len(cross_split_duplicates)
)

print(
    "Within-split duplicate groups:",
    len(within_split_duplicates)
)

print(
    "\nReport saved:",
    OUTPUT / "leakage_report.json"
)