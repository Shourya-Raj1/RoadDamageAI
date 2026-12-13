from pathlib import Path
import yaml
import torch

ROOT = Path(__file__).resolve().parents[1]
yaml_path = ROOT / "config" / "data.yaml"

with open(yaml_path, "r") as f:
    config = yaml.safe_load(f)

dataset_path = Path(config["path"])

print("===== CONFIGURATION VERIFICATION =====")

print("Dataset exists:", dataset_path.exists())

for split in ["train", "val", "test"]:
    folder = dataset_path / config[split]

    print(f"{split}: {folder.exists()}")

    assert folder.is_dir(), f"Missing folder: {folder}"

names = config["names"]

print("\nNumber of classes:", len(names))
print("Class mapping:", names)

if "nc" in config:
    assert config["nc"] == len(names), "Class count mismatch"

print("\n===== GPU VERIFICATION =====")

print("CUDA Available:", torch.cuda.is_available())

assert torch.cuda.is_available(), "GPU not available"

print("GPU:", torch.cuda.get_device_name(0))

print("\nConfiguration verified successfully!")