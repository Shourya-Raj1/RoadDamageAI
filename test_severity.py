
from backend.services.severity_service import (
    calculate_severity
)

import json


result = calculate_severity(
    damage_type="Pothole",
    confidence=0.94,
    bounding_box=[120, 240, 320, 410],
    image_width=640,
    image_height=640,
    total_damages=4
)

print("===== ROAD DAMAGE SEVERITY =====")

print(json.dumps(result, indent=4))
