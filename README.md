# Mapping Local Weather Patterns in Lagos, Nigeria

[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/YOUR_USERNAME/lagos-weather-patterns/blob/main/notebooks/lagos_weather_patterns.ipynb)

How much does the weather vary across Lagos? This project pulls 11 years of daily
weather data for a grid of points covering the Lagos area, turns it into maps, and
asks three questions: where is it warmer or wetter, how unusual was 2025, and does
elevation matter?

**[Explore the interactive map](https://YOUR_USERNAME.github.io/lagos-weather-patterns/)**
(click any point for its elevation, temperature, rainfall and 2025 anomaly; switch to
the satellite view or the climate-zone layer from the control in the corner).

## Key findings

- **Temperature varies little, but not randomly.** Mean temperature (2015-2024) ranges
  from about 26.3 °C to 27.1 °C across the area. The warmest spot is the southern coastal
  strip around 3.4-3.5°E; the coolest are in the north-west and north-east.
- **Rainfall differs more than temperature.** Mean annual rainfall ranges from roughly
  1,320 mm to 1,715 mm, with the wettest area in the south-east corner and the driest in
  the south around 3.4-3.5°E.
- **2025 was warmer than the baseline.** Compared with the 2015-2024 average, 2025 was
  about +0.2 °C warmer on average, up to +0.5 °C in the north-central part of the area,
  and close to zero in the far west.
- **Temperature falls with elevation.** A straight-line fit gives about **-0.69 °C per
  100 m** (r = -0.81), in the same range as the standard atmospheric value of about
  0.65 °C per 100 m. See the caveats below, as elevation here only spans 0-102 m.
- **Three climate zones.** K-means clustering on temperature, rainfall and seasonal
  range splits the area into three groups:

  | Zone | Mean temp (°C) | Rain (mm/yr) | Seasonal range (°C) | Mean elevation (m) | Character |
  |------|---------------:|-------------:|--------------------:|-------------------:|-----------|
  | 0    | 26.7 | 1,632 | 3.1 | 11 | Wettest, mostly the eastern side |
  | 1    | 26.5 | 1,500 | 3.5 | 45 | Cooler, higher, largest seasonal swing (northern band) |
  | 2    | 26.8 | 1,387 | 3.2 | 9  | Warmest and driest, south-central |

## Figures

| Mean temperature | Mean annual rainfall |
|:---:|:---:|
| ![Mean temperature](images/temperature.png) | ![Mean annual rainfall](images/rainfall.png) |

| 2025 temperature anomaly | Elevation vs temperature |
|:---:|:---:|
| ![2025 anomaly](images/anomaly.png) | ![Lapse rate](images/lapse_rate.png) |

| Climate zones |
|:---:|
| ![Climate zones](images/clusters.png) |

## How it works

1. **Grid:** 35 points at 0.1° spacing (about 11 km) covering 6.4-6.8°N and 3.1-3.7°E.
2. **Data:** daily mean temperature and total precipitation for 2015-01-01 to 2025-12-31
   (140,630 daily records) from the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api).
   The API also returns the elevation of each point.
3. **Summaries per point:** baseline = 2015-2024. Mean temperature, mean annual rainfall,
   seasonal range (warmest minus coolest monthly mean) and elevation. The 2025 anomaly is
   2025 mean temperature minus the baseline mean.
4. **Maps:** values are interpolated between points with cubic interpolation
   (`scipy.interpolate.griddata`) and drawn as filled contours.
5. **Lapse rate:** linear regression of mean temperature on elevation.
6. **Climate zones:** k-means (k = 3) on standardised temperature, rainfall and
   seasonal range.
7. **Interactive map:** built with [Folium](https://python-visualization.github.io/folium/).

## Repository structure

```
lagos-weather-patterns/
├── src/lagos_weather.py      # full pipeline as a runnable script
├── notebooks/                # the original Colab notebook, with outputs
├── data/daily_weather.csv    # downloaded daily data (cached so you needn't re-download)
├── images/                   # figures used above
├── docs/index.html           # interactive map (served by GitHub Pages)
├── requirements.txt
└── LICENSE
```

## Run it yourself

```bash
git clone https://github.com/YOUR_USERNAME/lagos-weather-patterns.git
cd lagos-weather-patterns
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/lagos_weather.py            # uses the cached data/daily_weather.csv
python src/lagos_weather.py --refresh  # re-download everything from the API
```

This regenerates the figures in `images/` and the map in `docs/index.html`. A fresh
download takes a few minutes because the script requests points in small batches to stay
within the free API's rate limits.

You can also use the notebook: click the **Open in Colab** badge at the top. The notebook
is written for Colab (it uses `google.colab.files` to download results), so use the script
for local runs.

To change the area, edit `LAT_MIN`, `LAT_MAX`, `LON_MIN`, `LON_MAX`, `STEP` and the dates
at the top of `src/lagos_weather.py`.

## Limitations

- **Reanalysis, not weather stations.** Open-Meteo's historical data comes from gridded
  reanalysis models, which are coarser than the 0.1° grid used here. Neighbouring points
  can draw on the same underlying model cell, so small differences between points should
  not be over-read.
- **Elevation is a model value and spans only 0-102 m.** Nine points have an elevation of
  0 m (coast, lagoon or sea). Elevation is also correlated with distance from the coast,
  so the lapse rate here mixes a height effect with a coastal effect.
- **Short baseline.** Ten years (2015-2024) is shorter than the 30-year period normally
  used for climate normals, so the 2025 "anomaly" is relative to a recent decade, not a
  long-term climate average.
- **Clusters are exploratory.** The three zones differ by only a few tenths of a degree
  and the choice of k = 3 was not validated (for example with silhouette scores).
- **One year of anomaly.** A single warm year does not show a trend.

## Possible next steps

- Compare against ground-station data (for example from NiMet) to check the model data.
- Add a multi-year trend instead of a single anomaly year.
- Try other cluster counts and validate them.
- Add monthly or seasonal maps, such as the rainy-season onset.

## Data and attribution

Weather data: [Open-Meteo.com](https://open-meteo.com/) (licensed
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Base map tiles: Esri.

## License

Code released under the [MIT License](LICENSE).

## Author

**YOUR NAME** · [GitHub](https://github.com/YOUR_USERNAME) · [LinkedIn](https://www.linkedin.com/in/YOUR_PROFILE/)
