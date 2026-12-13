from pathlib import Path
from collections import Counter
from PIL import Image
import matplotlib.pyplot as plt
import math
import json

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "datasets" / "RDD_SPLIT"
OUTPUT = ROOT / "reports" / "dataset_audit"

OUTPUT.mkdir(parents=True, exist_ok=True)

assert DATASET.exists(), "Dataset not found"

report = {}
image_extensions = {".jpg", ".jpeg", ".png"}

print("=" * 55)
print("ROADDAMAGEAI - DATASET QUALITY AUDIT")
print("=" * 55)

for split in ["train", "val", "test"]:

    image_dir = DATASET / split / "images"
    label_dir = DATASET / split / "labels"

    images = sorted([
        p for p in image_dir.iterdir()
        if p.suffix.lower() in image_extensions
    ])

    labels = list(label_dir.glob("*.txt"))

    class_counts = Counter()
    resolutions = Counter()
    country_counts = Counter()
    box_sizes = Counter()

    invalid_labels = 0
    duplicate_labels = 0
    background_images = 0
    missing_labels = 0
    corrupted_images = 0

    print(f"\nAnalyzing {split.upper()} dataset...")

    for index, image_path in enumerate(images, 1):

        # Image resolution
        try:
            with Image.open(image_path) as img:
                width, height = img.size
                img.verify()

            resolutions[f"{width}x{height}"] += 1

        except Exception:
            corrupted_images += 1
            continue

        # Country distribution
        country = image_path.stem.split("_")[0]
        country_counts[country] += 1

        # Find corresponding label
        label_path = label_dir / f"{image_path.stem}.txt"

        if not label_path.exists():
            missing_labels += 1
            continue

        lines = label_path.read_text(
            encoding="utf-8",
            errors="replace"
        ).splitlines()

        lines = [line for line in lines if line.strip()]

        if not lines:
            background_images += 1
            continue

        seen = set()

        for line in lines:

            try:
                values = tuple(map(float, line.split()))

                if len(values) != 5:
                    invalid_labels += 1
                    continue

                if not all(math.isfinite(v) for v in values):
                    invalid_labels += 1
                    continue

                cls, x, y, w, h = values

                if not (
                    cls.is_integer()
                    and 0 <= cls <= 4
                    and 0 <= x <= 1
                    and 0 <= y <= 1
                    and 0 < w <= 1
                    and 0 < h <= 1
                ):
                    invalid_labels += 1
                    continue

                if (
                    x - w / 2 < -0.001
                    or y - h / 2 < -0.001
                    or x + w / 2 > 1.001
                    or y + h / 2 > 1.001
                ):
                    invalid_labels += 1
                    continue

                if values in seen:
                    duplicate_labels += 1
                    continue

                seen.add(values)

                class_counts[int(cls)] += 1

                # Relative bounding-box area
                area = w * h

                if area < 0.01:
                    box_sizes["Small"] += 1
                elif area < 0.09:
                    box_sizes["Medium"] += 1
                else:
                    box_sizes["Large"] += 1

            except ValueError:
                invalid_labels += 1

        if index % 5000 == 0:
            print(f"Processed {index}/{len(images)} images")

    report[split] = {
        "images": len(images),
        "label_files": len(labels),
        "class_counts": dict(class_counts),
        "image_resolutions": dict(resolutions),
        "country_counts": dict(country_counts),
        "box_sizes": dict(box_sizes),
        "invalid_labels": invalid_labels,
        "duplicate_labels": duplicate_labels,
        "background_images": background_images,
        "missing_labels": missing_labels,
        "corrupted_images": corrupted_images
    }

    print(f"\n===== {split.upper()} RESULTS =====")
    print("Images:", len(images))
    print("Label files:", len(labels))

    print("\nClass distribution:")
    for cls in range(5):
        print(f"Class_{cls}: {class_counts[cls]}")

    print("\nTop image resolutions:")
    for resolution, count in resolutions.most_common(10):
        print(resolution, ":", count)

    print("\nBounding-box sizes:", dict(box_sizes))

    print("Invalid labels:", invalid_labels)
    print("Duplicate labels:", duplicate_labels)
    print("Background images:", background_images)
    print("Missing labels:", missing_labels)
    print("Corrupted images:", corrupted_images)

    # Save class distribution chart
    plt.figure(figsize=(9, 5))

    classes = [f"Class_{i}" for i in range(5)]
    counts = [class_counts[i] for i in range(5)]

    bars = plt.bar(classes, counts)

    plt.bar_label(bars)
    plt.title(f"{split.upper()} Class Distribution")
    plt.xlabel("Damage Class")
    plt.ylabel("Number of Annotations")
    plt.tight_layout()

    plt.savefig(
        OUTPUT / f"{split}_class_distribution.png",
        dpi=200
    )

    plt.close()

# Save complete audit report
with open(OUTPUT / "audit_report.json", "w") as f:
    json.dump(report, f, indent=4)

print("\n===== DATASET METADATA =====")

for file in DATASET.parent.rglob("*"):

    if file.is_file() and (
        file.suffix.lower() in [".yaml", ".yml", ".names"]
        or file.name.lower() == "classes.txt"
        or file.name.lower().startswith("readme")
    ):
        print("\nMetadata file:", file)
        print(file.read_text(
            encoding="utf-8",
            errors="replace"
        )[:5000])

print("\n===== AUDIT COMPLETED =====")
print("Reports saved at:", OUTPUT)