from pathlib import Path
from collections import Counter, defaultdict
import matplotlib.pyplot as plt
import numpy as np
import json

ROOT = Path(__file__).resolve().parents[1]

LABELS = ROOT / "datasets" / "RDD_SPLIT" / "train" / "labels"

OUTPUT = ROOT / "reports" / "class_analysis"
OUTPUT.mkdir(parents=True, exist_ok=True)

assert LABELS.exists(), "Training labels not found"

instance_counts = Counter()
image_counts = Counter()
class_areas = defaultdict(list)
class_widths = defaultdict(list)
class_heights = defaultdict(list)

print("===== DETAILED CLASS ANALYSIS =====")

for label_file in LABELS.glob("*.txt"):

    classes_in_image = set()
    seen = set()

    for line in label_file.read_text(
        encoding="utf-8"
    ).splitlines():

        try:
            values = tuple(map(float, line.split()))

            if len(values) != 5:
                continue

            cls, x, y, w, h = values

            if not np.all(np.isfinite(values)):
                continue

            if cls not in range(5):
                continue

            if not (0 < w <= 1 and 0 < h <= 1):
                continue

            if not (0 <= x <= 1 and 0 <= y <= 1):
                continue

            if (
                x - w / 2 < -0.001
                or y - h / 2 < -0.001
                or x + w / 2 > 1.001
                or y + h / 2 > 1.001
            ):
                continue

            if values in seen:
                continue

            seen.add(values)

            cls = int(cls)

            instance_counts[cls] += 1
            classes_in_image.add(cls)

            class_areas[cls].append(w * h)
            class_widths[cls].append(w)
            class_heights[cls].append(h)

        except ValueError:
            continue

    for cls in classes_in_image:
        image_counts[cls] += 1


report = {}

for cls in range(5):

    areas = np.array(class_areas[cls])

    small = np.sum(areas < 0.01)

    medium = np.sum(
        (areas >= 0.01) & (areas < 0.09)
    )

    large = np.sum(areas >= 0.09)

    small_percent = (
        float(small / len(areas) * 100)
        if len(areas) else 0
    )

    report[f"Class_{cls}"] = {
        "instances": instance_counts[cls],
        "unique_images": image_counts[cls],
        "small_objects": int(small),
        "medium_objects": int(medium),
        "large_objects": int(large),
        "small_objects_percent": small_percent,
        "mean_area_percent": (
            float(np.mean(areas) * 100)
            if len(areas) else 0
        ),
        "median_area_percent": (
            float(np.median(areas) * 100)
            if len(areas) else 0
        )
    }

    print(f"\n===== Class_{cls} =====")
    print("Total instances:", instance_counts[cls])
    print("Unique images:", image_counts[cls])
    print("Small objects:", small)
    print("Medium objects:", medium)
    print("Large objects:", large)
    print(f"Small objects percentage: {small_percent:.2f}%")


# Save JSON report
with open(OUTPUT / "class_analysis.json", "w") as f:
    json.dump(report, f, indent=4)


# Generate class-wise object size chart
classes = [f"Class_{i}" for i in range(5)]

small_values = [
    report[c]["small_objects"] for c in classes
]

medium_values = [
    report[c]["medium_objects"] for c in classes
]

large_values = [
    report[c]["large_objects"] for c in classes
]

x = np.arange(5)

plt.figure(figsize=(12, 6))

plt.bar(x - 0.25, small_values, 0.25, label="Small")
plt.bar(x, medium_values, 0.25, label="Medium")
plt.bar(x + 0.25, large_values, 0.25, label="Large")

plt.xticks(x, classes)
plt.ylabel("Number of annotations")
plt.title("Class-wise Bounding Box Size Analysis")
plt.legend()
plt.tight_layout()

plt.savefig(
    OUTPUT / "class_object_sizes.png",
    dpi=200
)

plt.close()

print("\n===== ANALYSIS COMPLETED =====")
print("Reports saved:", OUTPUT)