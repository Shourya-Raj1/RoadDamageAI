
from backend.services.gps_service import find_nearest_gps

import json


gps_records = [

    {
        "timestamp": 0,
        "latitude": 23.5204,
        "longitude": 87.3119,
        "accuracy": 5
    },

    {
        "timestamp": 2,
        "latitude": 23.5206,
        "longitude": 87.3121,
        "accuracy": 5
    },

    {
        "timestamp": 4,
        "latitude": 23.5208,
        "longitude": 87.3123,
        "accuracy": 5
    },

    {
        "timestamp": 6,
        "latitude": 23.5210,
        "longitude": 87.3125,
        "accuracy": 5
    }
]


result = find_nearest_gps(
    detection_timestamp=4.2,
    gps_records=gps_records
)

print("===== GPS SYNCHRONIZATION =====")

print(json.dumps(result, indent=4))
