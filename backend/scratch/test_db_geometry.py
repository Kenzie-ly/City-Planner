import os
import sys
import json
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.database import engine
from sqlalchemy import text

def test_query():
    with engine.connect() as conn:
        # Search for a common road name
        res = conn.execute(text("""
            SELECT name, highway, ST_AsGeoJSON(geometry) as geojson
            FROM osm_edges
            WHERE name IS NOT NULL AND name != ''
            LIMIT 5
        """)).mappings().all()
        for r in res:
            geom = json.loads(r["geojson"])
            print(f"Name: {r['name']}, Type: {r['highway']}, Coords count: {len(geom['coordinates'])}")

if __name__ == "__main__":
    test_query()
