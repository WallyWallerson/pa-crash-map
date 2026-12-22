"""The Colorado intersections with the most crashes ("hot spots"), written to web/public/data/co/hotspots.json by summaries_co.py.

Colorado gives intersections no number, but names both roads of nearly every crash. So this works like Maryland's list, with the same code
(hotspots_md.py): crashes with the same two road names show where a corner is, and every crash police marked as at an intersection,
related to one, or in a roundabout counts for the corner it was mapped within 250 feet of. No crash counts twice.

Only from 2024 on. Before that, too many crashes at intersections have no map point, and not evenly: in 2022, El Paso County (Colorado
Springs) had a point for 55% of them and Denver for 91%. From 2024 on it's 97% or more in the whole state (docs/co/DATA_NOTES.md).
"""

import re

from pipeline import hotspots_md

FIRST_YEAR = 2024
RAMP = re.compile(r"( (NB|SB|EB|WB|IB|OB|INBOUND|OUTBOUND))?( (ON|OFF|EXIT|SLIP))*( RAMPS?.*)?$")


def plain(road: str | None) -> str | None:
    """"I-225 NB ON RAMP" -> "I-225": at an interchange, police name each ramp. GVR is Green Valley Ranch, a part of Denver."""
    return road and (RAMP.sub("", road) or road).replace("GVR BLVD", "GREEN VALLEY RANCH BLVD")


def hotspots(con, last: int) -> dict:
    """`con` has a `crashes` table (data/processed/co_crashes.parquet)."""
    con.sql("""create or replace temp view corners as select * exclude (street, cross_road), road as street, coalesce(cross_road, '') as cross_road,
        serious_injury_count as nonfatal_injury_count from crashes where intersection = 1""")
    return hotspots_md.hotspots(con, last, "corners", FIRST_YEAR, "serious_injuries", "roads", plain)
