# Stage 0 check: every package in requirements.txt installed and imports.
# If this fails, run:  pip install -r requirements.txt


def test_packages_import():
    import duckdb
    import h3
    import pandas
    import pyarrow  # noqa: F401  (just checking it imports)

    # A tiny real use of each, so a broken install can't pass by accident.
    assert duckdb.sql("select 1 + 1").fetchall() == [(2,)]  # DuckDB 2.0 has no fetchone()
    assert pandas.DataFrame({"a": [1, 2]})["a"].sum() == 3
    assert h3.latlng_to_cell(40.27, -76.88, 7)  # Harrisburg, PA -> a hexagon id
