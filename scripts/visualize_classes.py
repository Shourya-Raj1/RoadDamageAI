from pathlib import Path
from collections import defaultdict
from PIL import Image, ImageDraw
import matplotlib.pyplot as plt
import random

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "datasets" / "RDD_SPLIT" / "train"
OUTPUT = ROOT / "reports" / "class_visualization"

OUTPUT.mkdir(parents=True, exist_ok=True)

random.seed(42)

image_dir = DATASET / "images"
label_dir = DATASET / "labels"

class_samples = defaultdict(list)

image_lookup = {
    p.stem: p
    for p in image_dir.iterdir()
    if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
}

print("Collecting class samples...")

for label_path in label_dir.glob("*.txt"):

    image_path = image_lookup.get(label_path.stem)

    if image_path is None:
        continue

    for line in label_path.read_text().splitlines():

        try:
            cls, x, y, w, h = map(float, line.split())

            if cls in range(5) and w > 0 and h > 0:
                class_samples[int(cls)].append(
                    (image_path, x, y, w, h)
                )

        except ValueError:
            continue

for cls in range(5):

    samples = class_samples[cls].copy()

    random.shuffle(samples)

    selected = []
    used_images = set()

    for sample in samples:

        if sample[0] not in used_images:
            selected.append(sample)
            used_images.add(sample[0])

        if len(selected) == 16:
            break

    fig, axes = plt.subplots(4, 4, figsize=(18, 16))

    for ax in axes.flat:
        ax.axis("off")

    for ax, sample in zip(axes.flat, selected):

        image_path, x, y, w, h = sample

        img = Image.open(image_path).convert("RGB")

        W, H = img.size

        x1 = max(0, int((x - w / 2) * W))
        y1 = max(0, int((y - h / 2) * H))
        x2 = min(W, int((x + w / 2) * W))
        y2 = min(H, int((y + h / 2) * H))

        draw = ImageDraw.Draw(img)

        draw.rectangle(
            [x1, y1, x2, y2],
            outline="red",
            width=max(3, int(W / 200))
        )

        ax.imshow(img)
        ax.set_title(image_path.stem, fontsize=9)

    plt.suptitle(
        f"Class_{cls} - Ground Truth Samples",
        fontsize=20
    )

    plt.tight_layout()

    output_file = OUTPUT / f"Class_{cls}.png"

    plt.savefig(output_file, dpi=150)
    plt.close()

    print("Saved:", output_file)

print("\n===== VISUALIZATION COMPLETED =====")