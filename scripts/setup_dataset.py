import kagglehub
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]

# Locate already downloaded dataset
path = Path(kagglehub.dataset_download(
    "aliabdelmenam/rdd-2022"
))

print("Downloaded dataset location:", path)

# Search for RDD_SPLIT folder
matches = [
    p for p in [path, *path.rglob("RDD_SPLIT")]
    if (p / "train" / "images").is_dir()
    and (p / "val" / "images").is_dir()
    and (p / "test" / "images").is_dir()
]

if len(matches) != 1:
    raise RuntimeError(
        f"Expected one dataset folder, found: {matches}"
    )

source = matches[0]

destination = ROOT / "datasets" / "RDD_SPLIT"

print("Source:", source)
print("Destination:", destination)

# Check available disk space
required = sum(
    f.stat().st_size
    for f in source.rglob("*")
    if f.is_file()
)

free = shutil.disk_usage(ROOT).free

print(f"Dataset size: {required / 1024**3:.2f} GB")
print(f"Free space: {free / 1024**3:.2f} GB")

if free < required:
    raise RuntimeError("Not enough free disk space.")

# Copy dataset into project
print("Copying dataset...")

shutil.copytree(
    source,
    destination,
    dirs_exist_ok=True
)

print("\n===== DATASET SETUP COMPLETED =====")
print("Final location:", destination)