from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
dataset_path = ROOT / "datasets" / "RDD_SPLIT"

total_images = 0
total_labels = 0

print("===== RDD2022 DATASET VERIFICATION =====")
print("Dataset Path:", dataset_path)
print("Dataset Exists:", dataset_path.exists())

for split in ["train", "val", "test"]:

    image_dir = dataset_path / split / "images"
    label_dir = dataset_path / split / "labels"

    images = [
        p for p in image_dir.iterdir()
        if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
    ] if image_dir.exists() else []

    labels = list(label_dir.glob("*.txt"))

    image_names = {p.stem for p in images}
    label_names = {p.stem for p in labels}

    total_images += len(images)
    total_labels += len(labels)

    print(f"\n{split.upper()}")
    print("Images:", len(images))
    print("Labels:", len(labels))
    print("Images without labels:", len(image_names - label_names))
    print("Labels without images:", len(label_names - image_names))

print("\n===== FINAL SUMMARY =====")
print("Total Images:", total_images)
print("Total Labels:", total_labels)