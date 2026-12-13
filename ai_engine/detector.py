
from pathlib import Path
from ultralytics import YOLO

import torch
import cv2
import json


ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    ROOT / "models" / "deployment" /
    "RoadDamageAI_YOLO26s.pt"
)

CONFIDENCE_PATH = (
    ROOT / "models" / "deployment" /
    "confidence_config.json"
)


class RoadDamageDetector:

    def __init__(self):

        print("Initializing RoadDamageAI...")

        if not MODEL_PATH.exists():
            raise FileNotFoundError(MODEL_PATH)

        if not CONFIDENCE_PATH.exists():
            raise FileNotFoundError(CONFIDENCE_PATH)

        self.device = (
            0 if torch.cuda.is_available()
            else "cpu"
        )

        self.model = YOLO(str(MODEL_PATH))

        self.image_size = 640

        self.class_names = {
            0: "Longitudinal Crack",
            1: "Transverse Crack",
            2: "Alligator Crack",
            3: "Pothole"
        }

        with open(CONFIDENCE_PATH, "r") as file:

            self.thresholds = {
                int(key): float(value)
                for key, value in json.load(file).items()
            }

        if set(self.thresholds) != set(self.class_names):
            raise ValueError(
                "Invalid confidence configuration"
            )

        expected = {
            0: "Longitudinal Crack (D00)",
            1: "Transverse Crack (D10)",
            2: "Alligator Crack (D20)",
            3: "Pothole (D40)"
        }

        if self.model.names != expected:
            raise ValueError(
                f"Unexpected model classes: "
                f"{self.model.names}"
            )

        print("Model loaded successfully")
        print("Device:", self.device)
        print("Confidence thresholds:", self.thresholds)


    def detect(self, image):

        if image is None or image.size == 0:
            raise ValueError("Invalid input image")

        height, width = image.shape[:2]

        result = self.model.predict(
            source=image,
            imgsz=self.image_size,
            device=self.device,
            conf=min(self.thresholds.values()),
            iou=0.7,
            max_det=300,
            rect=False,
            verbose=False
        )[0]

        detections = []

        if result.boxes is None:
            return detections

        boxes = result.boxes.xyxy.cpu().numpy()

        scores = result.boxes.conf.cpu().numpy()

        classes = (
            result.boxes.cls.cpu().numpy().astype(int)
        )

        for box, score, cls in zip(
            boxes, scores, classes
        ):

            cls = int(cls)
            score = float(score)

            if cls not in self.class_names:
                continue

            if score < self.thresholds[cls]:
                continue

            x1, y1, x2, y2 = map(float, box)

            x1 = max(0, min(width, x1))
            x2 = max(0, min(width, x2))
            y1 = max(0, min(height, y1))
            y2 = max(0, min(height, y2))

            box_width = x2 - x1
            box_height = y2 - y1

            if box_width <= 0 or box_height <= 0:
                continue

            box_area = box_width * box_height

            area_ratio = box_area / (width * height)

            detections.append({

                "class_id": cls,

                "damage_type": self.class_names[cls],

                "confidence": round(score, 4),

                "bbox": [
                    int(x1),
                    int(y1),
                    int(x2),
                    int(y2)
                ],

                "bbox_area_pixels": round(box_area, 2),

                "relative_area": round(area_ratio, 6),

                "area_percentage": round(
                    area_ratio * 100, 4
                )
            })

        return detections


    def draw_detections(self, image, detections):

        output = image.copy()

        colors = {
            0: (255, 150, 0),
            1: (255, 0, 255),
            2: (0, 200, 255),
            3: (0, 0, 255)
        }

        for detection in detections:

            x1, y1, x2, y2 = detection["bbox"]

            cls = detection["class_id"]

            color = colors[cls]

            label = (
                f"{detection['damage_type']} "
                f"{detection['confidence']:.2f}"
            )

            cv2.rectangle(
                output,
                (x1, y1),
                (x2, y2),
                color,
                2
            )

            cv2.putText(
                output,
                label,
                (x1, max(20, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )

        return output
