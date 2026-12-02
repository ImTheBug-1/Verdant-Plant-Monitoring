"""Deterministic in-memory simulation; no persistence or database access."""
from datetime import datetime, timedelta, timezone
from math import sin, cos

METRICS = [
    {'key': 'air_temp', 'label': 'Suhu lingkungan', 'unit': '°C', 'color': '#f5bf78'},
    {'key': 'air_humidity', 'label': 'Kelembapan lingkungan', 'unit': '%RH', 'color': '#66c9e8'},
    {'key': 'light', 'label': 'Intensitas cahaya', 'unit': 'lux', 'color': '#e4d47b'},
    {'key': 'soil_temp', 'label': 'Suhu tanah', 'unit': '°C', 'color': '#ce9ee8'},
    {'key': 'soil_moisture', 'label': 'Kelembapan tanah', 'unit': '%', 'color': '#63d6aa'},
    {'key': 'water', 'label': 'Level air', 'unit': '%', 'color': '#8baafa'},
]

def demo_data():
    end = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    rows = []
    for hour in range(45 * 24 + 1):
        timestamp = end - timedelta(hours=45 * 24 - hour)
        for plant in (1, 2):
            phase = hour / 24 * 6.283185
            values = [26 + plant + 3*sin(phase) + hour/1800,
                      68 + 8*cos(phase) - plant + hour/1000,
                      max(0, 9000*sin(phase - 1.5)) + plant*80,
                      24 + plant/2 + 1.5*sin(phase - .6),
                      62 - (hour % 72)/5 + plant*2,
                      90 - (hour % 120)/2 + plant]
            rows.append({'timestamp': timestamp.isoformat(), 'plant_id': plant,
                         **{metric['key']: round(value, 2) for metric, value in zip(METRICS, values)}})
    return {'mode': 'DEMO', 'metrics': METRICS,
            'plants': [{'plant_id': p, 'name': f'Tanaman {p}'} for p in (1, 2)], 'readings': rows}
