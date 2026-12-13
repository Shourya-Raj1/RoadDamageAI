from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]

LABELS = ROOT / "datasets" / "RDD_SPLIT" / "train" / "labels"

class4_only = 0
mixed_images = 0
cooccurrence = Counter()
instances = Counter()

for file in LABELS.glob("*.txt"):

    annotations = set()

    for line in file.read_text().splitlines():
        try:
            values = tuple(map(float, line.split()))

            if len(values) == 5 and values[0] in range(5):
                annotations.add(values)

        except ValueError:
            continue

    classes = {int(row[0]) for row in annotations}

    if 4 not in classes:
        continue

    if classes == {4}:
        class4_only += 1
    else:
        mixed_images += 1

    for cls in classes - {4}:
        cooccurrence[cls] += 1

    for row in annotations:
        instances[int(row[0])] += 1

print("===== CLASS_4 TARGETED ANALYSIS =====")

print("Class_4 only images:", class4_only)
print("Mixed class images:", mixed_images)
print("Total Class_4 images:", class4_only + mixed_images)

print("\nCo-occurring classes:")

for cls in range(4):
    print(f"Class_{cls}: {cooccurrence[cls]} images")

print("\nAnnotations in Class_4 images:")

for cls in range(5):
    print(f"Class_{cls}: {instances[cls]}")

print("\n===== ANALYSIS COMPLETED =====")