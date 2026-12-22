"""Rhode Island's files for the all-states map: a dot for each fatal crash. Not all crashes (docs/ri/DATA_NOTES.md).

Run from the project folder:   python -m pipeline.build_ri        (after python -m pipeline.download_ri)

The same steps as New Hampshire (build_nh.py). When Rhode Island publishes all its crashes, replace this with a build like
the other states' and take `fatalOnly` out of usStates.ts.
"""

from pipeline.build_nh import run

BOX = (41.10, 42.02, -71.91, -71.12)  # south, north, west, east

if __name__ == "__main__":
    run("ri", "Rhode Island", BOX)
