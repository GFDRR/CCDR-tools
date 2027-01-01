import importlib
import numpy as np
import pytest
import xarray as xr
import geopandas as gpd
from shapely.geometry import box


@pytest.mark.parametrize("module", ["gui_ci_utils", "gui_ci_timeseries_utils"])
def test_zonal_mean_uses_all_cells_on_global_grid(module, monkeypatch):
    # Regression test: on the global 0.25 degree grid the zonal mean only looked
    # at one cell in 103 along each axis, so almost every unit fell through to
    # the "nearest cell to the centroid" branch instead of being averaged.
    monkeypatch.chdir("tools/code")  # the modules read countries.csv on import
    utils = importlib.import_module(f"tools.code.{module}")

    lat = np.linspace(-90, 90, 721)
    lon = np.linspace(-180, 179.75, 1440)
    lon_grid, lat_grid = np.meshgrid(lon, lat)
    values = lat_grid ** 2 + 10 * np.sin(lon_grid)
    values[(lon_grid > 32) & (lon_grid < 33)] = np.nan  # no data, e.g. sea cells
    data = xr.DataArray(values, dims=("lat", "lon"), coords={"lat": lat, "lon": lon}, name="tas")

    units = gpd.GeoDataFrame(
        {"name": ["inland", "coastal", "smaller than a cell"]},
        geometry=[box(20.1, 1.1, 25.1, 6.1), box(30.1, 1.1, 34.1, 6.1), box(40.01, 1.01, 40.02, 1.02)],
        crs="EPSG:4326",
    )
    result = utils.calculate_zonal_stats(data, units)["tas_mean"]

    for unit, mean in zip(units.geometry[:2], result[:2]):
        x0, y0, x1, y1 = unit.bounds
        inside = (lon_grid > x0) & (lon_grid < x1) & (lat_grid > y0) & (lat_grid < y1)
        assert mean == pytest.approx(np.nanmean(values[inside]))
    # No cell centre inside: still falls back to the nearest cell
    assert result[2] == pytest.approx(values[np.argmin(abs(lat - 1.015)), np.argmin(abs(lon - 40.015))])
