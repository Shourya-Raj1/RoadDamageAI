from pathlib import Path
from collections import Counter
import shutil
import random
import os
import math
import yaml

ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "datasets" / "RDD_SPLIT"
DEST = ROOT / "datasets" / "RDD_BALANCED_V4"

TARGET_CLASS = 4
TARGET_COUNT = 8500
MAX_EXTRA_COPIES = 2

random.seed(42)


def read_labels(path):

    valid = set()

    for line in path.read_text().splitlines():

        try:
            row = tuple(map(float, line.split()))

            if len(row) != 5:
                continue

            if not all(math.isfinite(v) for v in row):
                continue

            cls, x, y, w, h = row

            if cls not in range(5):
                continue

            if not (0 <= x <= 1 and 0 <= y <= 1):
                continue

            if not (0 < w <= 1 and 0 < h <= 1):
                continue

            if (
                x - w / 2 < -0.001
                or y - h / 2 < -0.001
                or x + w / 2 > 1.001
                or y + h / 2 > 1.001
            ):
                continue

            valid.add(row)

        except ValueError:
            continue

    return valid


def link_image(source, destination):

    try:
        os.link(source, destination)

    except OSError:
        shutil.copy2(source, destination)


def main():

    print("===== TARGETED DATASET BALANCING =====")

    if DEST.exists():
        raise RuntimeError(
            "Balanced dataset already exists. "
            "Use a new destination for another experiment."
        )

    image_dir = SOURCE / "train" / "images"
    label_dir = SOURCE / "train" / "labels"

    out_images = DEST / "train" / "images"
    out_labels = DEST / "train" / "labels"

    out_images.mkdir(parents=True)
    out_labels.mkdir(parents=True)

    original_counts = Counter()
    balanced_counts = Counter()

    pure_samples = []
    mixed_samples = []

    images = sorted([
        p for p in image_dir.iterdir()
        if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    ])

    print("Preparing original training images...")

    for image in images:

        label = label_dir / f"{image.stem}.txt"

        if not label.exists():
            raise FileNotFoundError(label)

        link_image(image, out_images / image.name)

        shutil.copy2(
            label,
            out_labels / label.name
        )

        rows = read_labels(label)

        counts = Counter(int(row[0]) for row in rows)

        original_counts.update(counts)
        balanced_counts.update(counts)

        if TARGET_CLASS in counts:

            sample = (image, label, counts)

            if set(counts) == {TARGET_CLASS}:
                pure_samples.append(sample)
            else:
                mixed_samples.append(sample)

    print("Class_4-only images:", len(pure_samples))
    print("Mixed images:", len(mixed_samples))

    random.shuffle(pure_samples)
    random.shuffle(mixed_samples)

    # Prefer mixed images with fewer other annotations
    mixed_samples.sort(
        key=lambda sample: (
            sum(sample[2].values()) - sample[2][4]
        ) / sample[2][4]
    )

    added = 0
    copies = Counter()

    # Prioritize Class_4-only images
    for group in [pure_samples, mixed_samples]:

        for repeat in range(MAX_EXTRA_COPIES):

            for image, label, counts in group:

                if balanced_counts[4] >= TARGET_COUNT:
                    break

                if copies[image.stem] >= MAX_EXTRA_COPIES:
                    continue

                copies[image.stem] += 1

                new_stem = (
                    f"{image.stem}_balance_"
                    f"{copies[image.stem]}"
                )

                link_image(
                    image,
                    out_images / f"{new_stem}{image.suffix}"
                )

                shutil.copy2(
                    label,
                    out_labels / f"{new_stem}.txt"
                )

                balanced_counts.update(counts)
                added += 1

            if balanced_counts[4] >= TARGET_COUNT:
                break

        if balanced_counts[4] >= TARGET_COUNT:
            break

    # Reuse original class mapping
    with open(ROOT / "config" / "data.yaml") as file:
        config = yaml.safe_load(file)

    config["path"] = DEST.as_posix()
    config["train"] = "train/images"

    # Keep validation and test datasets unchanged
    config["val"] = (
        SOURCE / "val" / "images"
    ).as_posix()

    config["test"] = (
        SOURCE / "test" / "images"
    ).as_posix()

    yaml_path = ROOT / "config" / "data_balanced.yaml"

    with open(yaml_path, "w") as file:
        yaml.safe_dump(config, file, sort_keys=False)

    print("\n===== BEFORE VS AFTER =====")

    for cls in range(5):

        print(
            f"Class_{cls}: "
            f"{original_counts[cls]} -> "
            f"{balanced_counts[cls]}"
        )

    print("\nOriginal training images:", len(images))
    print("Additional training entries:", added)
    print("Balanced training images:", len(images) + added)

    print("Target achieved:",
          balanced_counts[4] >= TARGET_COUNT)

    print("\nDataset:", DEST)
    print("Configuration:", yaml_path)

    print("\n===== BALANCING COMPLETED =====")


if __name__ == "__main__":
    main()