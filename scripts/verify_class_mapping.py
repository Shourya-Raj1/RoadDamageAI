from pathlib import Path
from collections import Counter, defaultdict
import xml.etree.ElementTree as ET
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

DATASET = ROOT / "datasets" / "RDD_SPLIT"
XML_ROOT = ROOT / "datasets" / "original_annotations"

OUTPUT = ROOT / "reports" / "class_mapping"
OUTPUT.mkdir(parents=True, exist_ok=True)

IOU_THRESHOLD = 0.90


def calculate_iou(a, b):

    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])

    intersection = (
        max(0, x2 - x1) *
        max(0, y2 - y1)
    )

    area_a = (
        max(0, a[2] - a[0]) *
        max(0, a[3] - a[1])
    )

    area_b = (
        max(0, b[2] - b[0]) *
        max(0, b[3] - b[1])
    )

    union = area_a + area_b - intersection

    return intersection / union if union > 0 else 0


def read_xml(path):

    root = ET.parse(path).getroot()

    width = float(root.findtext("size/width"))
    height = float(root.findtext("size/height"))

    annotations = []

    for obj in root.findall("object"):

        name = obj.findtext("name").strip()

        box = obj.find("bndbox")

        if box is None:
            continue

        xmin = float(box.findtext("xmin")) / width
        ymin = float(box.findtext("ymin")) / height
        xmax = float(box.findtext("xmax")) / width
        ymax = float(box.findtext("ymax")) / height

        annotations.append((
            name,
            [xmin, ymin, xmax, ymax]
        ))

    return annotations


def read_yolo(path):

    annotations = []

    rows = set()

    for line in path.read_text().splitlines():

        try:

            values = tuple(map(float, line.split()))

            if len(values) == 5:
                rows.add(values)

        except ValueError:
            continue

    for cls, x, y, w, h in rows:

        if cls not in range(5):
            continue

        annotations.append((
            int(cls),
            [
                x - w / 2,
                y - h / 2,
                x + w / 2,
                y + h / 2
            ]
        ))

    return annotations


def main():

    print("===== ORIGINAL CLASS MAPPING VERIFICATION =====")

    xml_files = sorted(XML_ROOT.rglob("*.xml"))

    print("Original XML files:", len(xml_files))

    if not xml_files:
        print("No original XML annotations found.")
        return

    xml_index = defaultdict(list)

    for path in xml_files:
        xml_index[path.stem.lower()].append(path)

    mapping = defaultdict(Counter)
    matched_images = 0
    matched_boxes = 0
    unmatched_boxes = 0
    ambiguous_files = 0
    error_files = 0

    unmatched_by_class = Counter()

    for split in ["train", "val", "test"]:

        print(f"\nChecking {split} split...")

        label_dir = DATASET / split / "labels"

        for label_path in sorted(label_dir.glob("*.txt")):

            candidates = xml_index.get(
                label_path.stem.lower(), []
            )

            if not candidates:
                continue

            if len(candidates) != 1:
                ambiguous_files += 1
                continue

            xml_path = candidates[0]

            try:

                original = read_xml(xml_path)
                converted = read_yolo(label_path)

            except Exception:
                error_files += 1
                continue

            matched_images += 1

            # Generate possible bounding-box matches

            pairs = []

            for yi, (cls, yolo_box) in enumerate(converted):

                for xi, (name, xml_box) in enumerate(original):

                    iou = calculate_iou(yolo_box, xml_box)

                    if iou >= IOU_THRESHOLD:
                        pairs.append((iou, yi, xi))

            # Highest IoU matches first

            pairs.sort(reverse=True)

            used_yolo = set()
            used_xml = set()

            for iou, yi, xi in pairs:

                if yi in used_yolo or xi in used_xml:
                    continue

                cls = converted[yi][0]
                name = original[xi][0]

                mapping[cls][name] += 1

                used_yolo.add(yi)
                used_xml.add(xi)

                matched_boxes += 1

            for yi, (cls, _) in enumerate(converted):

                if yi not in used_yolo:

                    unmatched_boxes += 1
                    unmatched_by_class[cls] += 1

    print("\n===== MATCHING SUMMARY =====")

    print("Matched image filenames:", matched_images)
    print("Matched bounding boxes:", matched_boxes)
    print("Unmatched YOLO boxes:", unmatched_boxes)
    print("Ambiguous filenames skipped:", ambiguous_files)
    print("Files with errors:", error_files)

    print("\n===== CLASS MAPPING RESULTS =====")

    rows = []

    for cls in range(5):

        counts = mapping[cls]
        total = sum(counts.values())

        print(f"\nClass_{cls}")

        print("Total matched boxes:", total)
        print("Unmatched boxes:", unmatched_by_class[cls])

        if total == 0:
            print("Status: NOT VERIFIED")
            continue

        for name, count in counts.most_common():

            percentage = count / total * 100

            print(
                f"  {name}: {count} matches "
                f"({percentage:.2f}%)"
            )

            rows.append({
                "YOLO_Class": cls,
                "Original_Code": name,
                "Matched_Boxes": count,
                "Agreement_Percentage": percentage
            })

        best_name, best_count = counts.most_common(1)[0]

        agreement = best_count / total * 100

        print("Most likely mapping:", best_name)
        print(f"Agreement: {agreement:.2f}%")

        if total >= 30 and agreement >= 95:
            print("Status: STRONG MAPPING EVIDENCE")
        else:
            print("Status: NEEDS FURTHER VERIFICATION")

    df = pd.DataFrame(
        rows,
        columns=[
            "YOLO_Class",
            "Original_Code",
            "Matched_Boxes",
            "Agreement_Percentage"
        ]
    )

    df.to_csv(
        OUTPUT / "class_mapping_report.csv",
        index=False
    )

    print("\nReport saved:", OUTPUT)

    print("\n===== VERIFICATION COMPLETED =====")


if __name__ == "__main__":
    main()