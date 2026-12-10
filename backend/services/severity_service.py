
import math


# Experimental severity weights
AREA_WEIGHT = 0.50
DENSITY_WEIGHT = 0.30
TYPE_WEIGHT = 0.20

MIN_CONFIDENCE = 0.25

# Provisional damage category weights
DAMAGE_WEIGHTS = {
    "pothole": 1.0,
    "alligator crack": 0.8,
    "transverse crack": 0.6,
    "longitudinal crack": 0.5,
    "other road damage": 0.5
}


def calculate_damage_area(
    bounding_box,
    image_width,
    image_height
):

    if image_width <= 0 or image_height <= 0:
        raise ValueError("Invalid image dimensions")

    if len(bounding_box) != 4:
        raise ValueError("Invalid bounding box")

    if not all(math.isfinite(v) for v in bounding_box):
        raise ValueError("Invalid coordinates")

    x1, y1, x2, y2 = bounding_box

    # Keep coordinates inside image boundaries
    x1 = max(0, min(x1, image_width))
    x2 = max(0, min(x2, image_width))
    y1 = max(0, min(y1, image_height))
    y2 = max(0, min(y2, image_height))

    width = max(0, x2 - x1)
    height = max(0, y2 - y1)

    if width == 0 or height == 0:
        raise ValueError("Bounding box has no valid area")

    damage_area = width * height

    image_area = image_width * image_height

    return damage_area / image_area


def calculate_damage_density(total_damages):

    if total_damages < 1:
        raise ValueError("Damage count must be positive")

    # Experimental count-based density proxy
    return min(total_damages / 10, 1.0)


def classify_severity(score):

    if score < 0.30:
        return "Low"

    elif score < 0.65:
        return "Medium"

    else:
        return "High"


def calculate_severity(
    damage_type,
    confidence,
    bounding_box,
    image_width,
    image_height,
    total_damages=1
):

    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise ValueError("Invalid confidence")

    if confidence < MIN_CONFIDENCE:

        return {
            "status": "rejected",
            "reason": "Low detection confidence"
        }

    relative_area = calculate_damage_area(
        bounding_box,
        image_width,
        image_height
    )

    # Normalize relative area.
    # 20% image coverage reaches maximum area score.
    area_score = min(relative_area / 0.20, 1.0)

    density_score = calculate_damage_density(
        total_damages
    )

    type_score = DAMAGE_WEIGHTS.get(
        damage_type.strip().lower(),
        0.5
    )

    severity_score = (
        AREA_WEIGHT * area_score
        + DENSITY_WEIGHT * density_score
        + TYPE_WEIGHT * type_score
    )

    severity_level = classify_severity(
        severity_score
    )

    return {
        "status": "success",
        "damage_type": damage_type,
        "confidence": confidence,
        "damage_area": round(relative_area, 4),
        "area_score": round(area_score, 4),
        "damage_density": round(density_score, 4),
        "type_score": type_score,
        "severity_score": round(severity_score, 4),
        "severity_level": severity_level
    }
