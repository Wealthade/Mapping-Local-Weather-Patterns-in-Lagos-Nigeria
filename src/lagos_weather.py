"""Mapping local weather patterns in Lagos, Nigeria.

Downloads 11 years of daily weather for a grid of points around Lagos from the
Open-Meteo Historical Weather API, summarises each point, and produces:

  * interpolated maps of temperature, rainfall and the latest-year anomaly
  * an elevation vs. temperature (lapse rate) plot
  * k-means climate zones
  * an interactive Folium map (HTML)

Run from the repository root:

    python src/lagos_weather.py              # uses data/daily_weather.csv if present
    python src/lagos_weather.py --refresh    # re-download from the API
"""

import argparse
import time
from pathlib import Path

import branca.colormap as cm
import folium
import matplotlib

matplotlib.use("Agg")  # no display needed, we only save files
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from scipy.interpolate import griddata
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

# ---------------------------------------------------------------- settings
LAT_MIN, LAT_MAX = 6.4, 6.8
LON_MIN, LON_MAX = 3.1, 3.7
STEP = 0.1                      # grid spacing in degrees
START, END = "2015-01-01", "2025-12-31"
TARGET_YEAR = 2025              # the year compared against the baseline
N_CLUSTERS = 3
URL = "https://archive-api.open-meteo.com/v1/archive"

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "daily_weather.csv"
IMG_DIR = ROOT / "images"
MAP_PATH = ROOT / "docs" / "index.html"


# ---------------------------------------------------------------- data
def make_grid():
    lats = np.arange(LAT_MIN, LAT_MAX + 1e-9, STEP)
    lons = np.arange(LON_MIN, LON_MAX + 1e-9, STEP)
    sites = pd.DataFrame(
        [(round(la, 3), round(lo, 3)) for la in lats for lo in lons],
        columns=["lat", "lon"],
    )
    sites["site_id"] = sites.index
    return sites


def get_json(params, tries=5):
    for i in range(tries):
        r = requests.get(URL, params=params, timeout=120)
        if r.status_code == 429:            # rate limited: wait and retry
            time.sleep(30 * (i + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Rate limited by Open-Meteo, try again later")


def fetch_chunk(chunk):
    params = {
        "latitude": ",".join(map(str, chunk.lat)),
        "longitude": ",".join(map(str, chunk.lon)),
        "start_date": START,
        "end_date": END,
        "daily": "temperature_2m_mean,precipitation_sum",
        "timezone": "UTC",
    }
    data = get_json(params)
    if isinstance(data, dict):              # a single point returns a dict
        data = [data]
    frames = []
    for site_id, d in zip(chunk.site_id, data):
        df = pd.DataFrame(d["daily"])
        df["site_id"] = site_id
        df["elevation"] = d["elevation"]
        frames.append(df)
    return pd.concat(frames)


def load_daily(sites, refresh=False):
    if CACHE.exists() and not refresh:
        print(f"Using cached data: {CACHE.relative_to(ROOT)}")
        return pd.read_csv(CACHE)
    parts = []
    for i in range(0, len(sites), 5):
        parts.append(fetch_chunk(sites.iloc[i:i + 5]))
        print("fetched", min(i + 5, len(sites)), "of", len(sites))
        time.sleep(2)                       # be polite to the free API
    daily = pd.concat(parts, ignore_index=True)
    CACHE.parent.mkdir(exist_ok=True)
    daily.to_csv(CACHE, index=False)
    return daily


def summarise(daily, sites):
    daily = daily.copy()
    daily["time"] = pd.to_datetime(daily["time"])
    daily["year"] = daily.time.dt.year
    daily["month"] = daily.time.dt.month

    base = daily[daily.year < TARGET_YEAR]          # baseline period
    current = daily[daily.year == TARGET_YEAR]

    monthly_t = base.groupby(["site_id", "month"]).temperature_2m_mean.mean().unstack()
    summary = pd.DataFrame({
        "mean_temp": base.groupby("site_id").temperature_2m_mean.mean(),
        "annual_precip": (base.groupby(["site_id", "year"]).precipitation_sum.sum()
                          .groupby("site_id").mean()),
        "seasonal_range": monthly_t.max(axis=1) - monthly_t.min(axis=1),
        "elevation": base.groupby("site_id").elevation.first(),
    })
    summary["anomaly"] = (current.groupby("site_id").temperature_2m_mean.mean()
                          - summary["mean_temp"])
    return sites.merge(summary.reset_index(), on="site_id").dropna()


# ---------------------------------------------------------------- plots
def plot_field(sites, column, title, label, cmap, fname, levels=15):
    gx, gy = np.meshgrid(np.linspace(LON_MIN, LON_MAX, 200),
                         np.linspace(LAT_MIN, LAT_MAX, 200))
    z = griddata(sites[["lon", "lat"]].values, sites[column].values,
                 (gx, gy), method="cubic")
    fig, ax = plt.subplots(figsize=(9, 6))
    cs = ax.contourf(gx, gy, z, levels=levels, cmap=cmap)
    ax.scatter(sites.lon, sites.lat, c="k", s=8)
    # a degree of longitude is shorter than a degree of latitude
    ax.set_aspect(1 / np.cos(np.radians(sites.lat.mean())))
    ax.set(title=title, xlabel="Longitude", ylabel="Latitude")
    fig.colorbar(cs, label=label)
    fig.savefig(IMG_DIR / fname, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_lapse_rate(sites):
    slope, intercept = np.polyfit(sites.elevation, sites.mean_temp, 1)
    print(f"Lapse rate: {slope * 100:.2f} degrees C per 100 m")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.scatter(sites.elevation, sites.mean_temp)
    xs = np.array([sites.elevation.min(), sites.elevation.max()])
    ax.plot(xs, slope * xs + intercept, color="red")
    ax.set(xlabel="Elevation (m)", ylabel="Mean temperature (C)")
    fig.savefig(IMG_DIR / "lapse_rate.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def cluster_sites(sites):
    features = ["mean_temp", "annual_precip", "seasonal_range"]
    x = StandardScaler().fit_transform(sites[features])
    sites["cluster"] = KMeans(n_clusters=N_CLUSTERS, n_init=10,
                              random_state=0).fit_predict(x)
    print(sites.groupby("cluster")[features + ["elevation"]].mean().round(1))

    fig, ax = plt.subplots(figsize=(9, 6))
    sc = ax.scatter(sites.lon, sites.lat, c=sites.cluster, cmap="Set2", s=120)
    ax.set_aspect(1 / np.cos(np.radians(sites.lat.mean())))
    ax.set(title="Climate zones (k-means)", xlabel="Longitude", ylabel="Latitude")
    fig.colorbar(sc, label="cluster")
    fig.savefig(IMG_DIR / "clusters.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    return sites


def build_map(sites):
    cmap = cm.LinearColormap(["blue", "yellow", "red"],
                             vmin=sites.mean_temp.min(), vmax=sites.mean_temp.max(),
                             caption="Mean temperature (C)")
    esri = "https://server.arcgisonline.com/ArcGIS/rest/services"
    fmap = folium.Map(
        location=[sites.lat.mean(), sites.lon.mean()], zoom_start=10,
        tiles=f"{esri}/World_Street_Map/MapServer/tile/{{z}}/{{y}}/{{x}}",
        attr="Tiles &copy; Esri",
    )
    folium.TileLayer(
        tiles=f"{esri}/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}",
        attr="Tiles &copy; Esri", name="Satellite",
    ).add_to(fmap)

    temp_layer = folium.FeatureGroup(name="Mean temperature")
    zone_layer = folium.FeatureGroup(name="Climate zones", show=False)
    zone_colors = ["#1b9e77", "#d95f02", "#7570b3", "#e7298a", "#66a61e"]

    for _, s in sites.iterrows():
        popup = folium.Popup(
            f"Elevation: {s.elevation:.0f} m<br>"
            f"Mean temp: {s.mean_temp:.1f} C<br>"
            f"Rain: {s.annual_precip:.0f} mm/yr<br>"
            f"{TARGET_YEAR} anomaly: {s.anomaly:+.2f} C",
            max_width=250)
        folium.CircleMarker([s.lat, s.lon], radius=9, color=cmap(s.mean_temp),
                            fill=True, fill_opacity=0.85, popup=popup).add_to(temp_layer)
        folium.CircleMarker([s.lat, s.lon], radius=9,
                            color=zone_colors[int(s.cluster)],
                            fill=True, fill_opacity=0.85, popup=popup).add_to(zone_layer)

    temp_layer.add_to(fmap)
    zone_layer.add_to(fmap)
    cmap.add_to(fmap)
    folium.LayerControl().add_to(fmap)
    MAP_PATH.parent.mkdir(exist_ok=True)
    fmap.save(str(MAP_PATH))
    print("Saved", MAP_PATH.relative_to(ROOT))


# ---------------------------------------------------------------- main
def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", action="store_true",
                        help="re-download the data instead of using the cached CSV")
    args = parser.parse_args()

    IMG_DIR.mkdir(exist_ok=True)
    sites = make_grid()
    print(len(sites), "grid points")

    daily = load_daily(sites, refresh=args.refresh)
    sites = summarise(daily, sites)
    print(sites.describe().round(2))

    plot_field(sites, "mean_temp", "Mean temperature (baseline)",
               "degrees C", "RdYlBu_r", "temperature.png")
    plot_field(sites, "annual_precip", "Mean annual precipitation",
               "mm per year", "Blues", "rainfall.png")
    m = sites.anomaly.abs().max()
    plot_field(sites, "anomaly", f"{TARGET_YEAR} temperature anomaly vs baseline",
               "degrees C", "RdBu_r", "anomaly.png", levels=np.linspace(-m, m, 15))
    plot_lapse_rate(sites)
    sites = cluster_sites(sites)
    build_map(sites)


if __name__ == "__main__":
    main()
