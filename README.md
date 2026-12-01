# UAV Multispectral Vegetation Index Generator

A small desktop tool for turning calibrated UAV multispectral orthomosaics into vegetation-index maps, summary statistics, histograms, and correlation plots. I built the workflow around the kinds of images researchers routinely export from Pix4D and use in ArcGIS Pro. You don't need to write Python to calculate an index: select the input bands, choose the indices, and start processing.

The interface is built with Tkinter. Raster calculations run in a separate worker thread, so the window stays responsive. Large images are read in 512 × 512 pixel windows rather than loaded into RAM all at once.

## What it does

- Reads **one multiband GeoTIFF** or **several already aligned single-band GeoTIFFs**.
- Lets you map Blue, Green, Red, Red Edge, NIR, and optionally SWIR to actual image bands.
- Supports reflectance stored as `0–1` or scaled values such as `0–10000`.
- Previews an RGB composite, optionally with a shapefile/GeoPackage study-area outline.
- Optionally masks outputs to a polygon study area, while respecting the input raster's NoData mask.
- Produces a georeferenced Float32 GeoTIFF for each selected index.
- Optionally produces PNG map previews, sampled histograms, CSV statistics, PDF reports, raster overviews, and Pearson correlation analyses.
- Shows progress messages and a Cancel button.

**Important:** The band names in the interface are not a claim about any particular camera's band order. Verify your own Sentera/Pix4D output metadata before assigning bands.

## Installation (Windows + VS Code)

1. Extract this project ZIP.
2. Open the extracted `UAV_Multispectral_VI_Generator` folder in VS Code.
3. Open **Terminal → New Terminal**.
4. Run the following commands in a **PowerShell** terminal, one at a time:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

If PowerShell blocks activation, you can avoid changing its security settings and use:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```

For **Git Bash**, activate with `source .venv/Scripts/activate` instead.

If the `py` command is not available, try `python -m venv .venv`. Use Python 3.10 or newer. On some systems, installing Fiona/Rasterio is easier with conda-forge, but standard pip wheels are usually available.

For later sessions, open the same folder, activate `.venv`, and run `python main.py`. You do **not** need to reinstall packages each time.

## Using the application

### 1. Input & Bands

Choose **one multiband GeoTIFF** or **separate band files**. Separate files must already have the same CRS, pixel dimensions, transform, and raster extent; the program will stop if they are misaligned. It does not silently resample spectral bands.

Use the band selectors to assign the correct Blue, Green, Red, Red Edge, and NIR bands. SWIR is optional and only needed for the Gao NDWI formula. Most five-band multispectral cameras do **not** have SWIR, so that index will be unavailable unless you supply a real SWIR band.

Set **Reflectance divisor**:

- `1` if pixel values are already reflectance in approximately the `0–1` range.
- `10000` if a value of `5000` represents reflectance `0.5`.
- Another positive divisor if your processing software uses a different scale.

Do not treat uncalibrated digital numbers as reflectance. In particular, SAVI, OSAVI, EVI, EVI2, and MSAVI2 contain constants that assume reflectance units. Confirm radiometric calibration in the orthomosaic processing workflow first.

Optionally choose a `.shp` or `.gpkg` polygon file. It is reprojected internally to the raster CRS before masking. The study area must intersect valid raster pixels. If you leave it blank, the program processes the orthomosaic's valid-data footprint, which may include neighboring fields. A GeoTIFF's bounding rectangle is normal; pixels outside the mask are written as NoData.

Click **Preview RGB and mask** to check your mapping and study area before starting. The preview is downsampled for speed and contrast-stretched for display; the analysis uses the original raster pixels.

### 2. Indices

Select any combination of indices. The interface shows the equation and required bands. The program will warn if a selected index needs a band that has not been assigned.

### 3. Output & Analysis

Choose an output folder. You can optionally enter an **output EPSG** code; leaving it blank preserves the original CRS. A different EPSG triggers real raster reprojection, not just a metadata change. Descriptive statistics and correlation coefficients are computed on the original aligned pixel grid, before optional output reprojection.

Enable only the analyses you need:

- **Statistics + CSV:** exact minimum, maximum, mean, standard deviation, and valid-pixel count from every valid source-grid pixel. When sampling is enabled, median and percentile estimates are also included for indices.
- **Histograms:** sampled distribution of pixel values, with the horizontal display limited to the sampled 1st–99th percentile range. Mean and median lines are shown. The Y-axis is the percentage of sampled pixels per bin.
- **PDF report:** includes input details, statistics, index formulas, and optional histogram/correlation graphics. Statistics must be enabled (or will be calculated automatically for the report).
- **Index previews:** downsampled, color-stretched PNG maps. Use GeoTIFFs—not previews—for numerical analysis.
- **Raster pyramids:** optional reduced-resolution overviews for faster display in GIS. ArcGIS Pro may still ask to calculate its own display statistics.
- **Correlation:** exact pairwise Pearson *r* for every pair of selected indices, plus a heatmap, a sampled scatterplot, and sampled pixel values in CSV format.

For the scatterplot, choose **X index** and **Y index** from the indices you selected. You can use the same tool to compare NDVI against NDRE, GNDVI, EVI2, etc. A scatterplot needs at least two selected indices.

**Correlation and scatterplot are different things:** Pearson *r* is computed from **all valid paired pixels** in the study area. The scatterplot uses a reproducible bounded sample (default 100,000 pixels) to keep the plot and CSV manageable. The sample contains pixels where **all selected indices** are finite, so it may exclude more pixels than an individual correlation pair. If a band or index is constant, correlation is mathematically undefined and is recorded as `NaN`.

Correlations between indices that share spectral bands can be high simply because their formulas share inputs. A high correlation does **not** prove that two indices perform equally well for crop stress or weed classification.

### 4. Processing

Click **Start processing**. The application reads each window once and calculates all selected indices in that window, which is generally faster than rereading the orthomosaic for every index. The log displays window progress and reports `NDVI — Completed`, `NDRE — Completed`, etc., after all source windows have been written. It then generates the optional analyses.

Click **Cancel** to stop a running job. Partial files may remain in the output folder after cancellation; remove them before rerunning into the same folder.

## Vegetation indices and formulas

All symbols below represent **calibrated reflectance**, ideally on a 0–1 scale: `B` = blue, `G` = green, `R` = red, `RE` = red edge, `N` = near infrared, and `S` = shortwave infrared. Division by zero or mathematically undefined results are written as NoData.

| Index | Full name | Formula | Bands |
|---|---|---|---|
| NDVI | Normalized Difference Vegetation Index | `(N-R)/(N+R)` | N, R |
| GNDVI | Green Normalized Difference Vegetation Index | `(N-G)/(N+G)` | N, G |
| NDRE | Normalized Difference Red Edge Index | `(N-RE)/(N+RE)` | N, RE |
| SAVI | Soil Adjusted Vegetation Index | `1.5*(N-R)/(N+R+0.5)` | N, R |
| OSAVI | Optimized Soil Adjusted Vegetation Index | `1.16*(N-R)/(N+R+0.16)` | N, R |
| MSAVI2 | Modified Soil Adjusted Vegetation Index 2 | `(2*N+1-sqrt((2*N+1)^2-8*(N-R)))/2` | N, R |
| EVI | Enhanced Vegetation Index | `2.5*(N-R)/(N+6*R-7.5*B+1)` | N, R, B |
| EVI2 | Two-band Enhanced Vegetation Index | `2.5*(N-R)/(N+2.4*R+1)` | N, R |
| GCI | Green Chlorophyll Index | `N/G-1` | N, G |
| RECI | Red Edge Chlorophyll Index | `N/RE-1` | N, RE |
| DVI | Difference Vegetation Index | `N-R` | N, R |
| RVI | Ratio Vegetation Index | `N/R` | N, R |
| SIPI | Structure Insensitive Pigment Index | `(N-B)/(N-R)` | N, B, R |
| ARVI | Atmospherically Resistant Vegetation Index | `(N-(2*R-B))/(N+(2*R-B))` | N, R, B |
| VARI | Visible Atmospherically Resistant Index | `(G-R)/(G+R-B)` | G, R, B |
| MGRVI | Modified Green Red Vegetation Index | `(G²-R²)/(G²+R²)` | G, R |
| GLI | Green Leaf Index | `(2*G-R-B)/(2*G+R+B)` | G, R, B |
| NDWI_GAO | Normalized Difference Water Index (Gao) | `(N-S)/(N+S)` | N, S (SWIR required) |

These are the exact formula variants implemented in `core/indices.py`. A few abbreviations are used for multiple formulas in the literature; always cite the equation you actually used. `NDWI_GAO` is not the green–NIR water-body NDWI. **Do not invent SWIR from NIR or red-edge data.**

## Output folders

```text
Your_Output_Folder/
├── GeoTIFF/               NDVI.tif, NDRE.tif, ...
├── Preview/               Optional color-stretched index maps
├── Histograms/            Optional sampled index histograms
├── Reports/               VI_Statistics.csv, Multispectral_VI_Report.pdf
├── Correlation/           Pearson_Correlation_Matrix.csv
│                          Correlation_Heatmap.png
│                          Scatter_NDVI_vs_NDRE.png (example)
│                          Scatter_Sample.csv
├── Processing_Settings.json
└── Processing_Log.txt
```

Folders are created only when the corresponding option is selected (except the GeoTIFF folder).

## How to interpret the results

**Histogram:** The X-axis shows index values; the Y-axis shows the percentage of sampled pixels in each bin. A tall peak means many pixels have similar index values. It does not, by itself, identify weeds or crop health. The 1st–99th percentile view is for readability, not a removal of extreme values from the output GeoTIFF.

**Pearson correlation:** Values near `+1` indicate a strong positive linear relationship; values near `−1` indicate a strong negative relationship; values near `0` indicate little *linear* relationship. The correlation matrix compares **index values at corresponding pixels** within the same orthomosaic, not the spatial similarity of two separate fields. Nearby UAV pixels are spatially autocorrelated; millions of pixels do not imply millions of independent field replicates.

**Scatterplot:** Each dot is a sampled image pixel. X and Y are the two indices you chose. The plot can reveal curved relationships, clusters, and outliers that a single Pearson coefficient might miss.

**Statistics:** Min/max/mean/standard deviation and valid pixel counts are exact over valid source-grid pixels. Median and percentiles, when present, are **sample estimates**. Index values are not automatically percentage vegetation cover or crop yield.

## Limitations and good practice

- A multiband file must have correct band assignments and radiometric calibration. Incorrect band order can produce convincing-looking but meaningless maps.
- Separate spectral-band GeoTIFFs must already be co-registered. The tool validates grids but does not align them automatically.
- A shapefile mask uses the geometry in the file. If the file includes a swamp, road, or other unwanted area, the analysis includes it unless the polygons exclude it.
- A TIFF is rectangular by definition; outside-mask pixels are NoData, not a cropped polygon-shaped file.
- Correlations are descriptive, not proof of agronomic causation. Shared bands and spatial autocorrelation matter.
- An input CRS is required. The output EPSG option reprojects saved rasters but does not change source-grid correlation calculations.
- Exact correlation matrices can add computation time if many indices are selected; disable the option when you only need GeoTIFFs.
- PNG previews and sampled histograms are visualization products. Use the original GeoTIFFs for quantitative GIS work.
- Do not upload private or licensed orthomosaics to a public GitHub repository without permission.

## Run the included tests

```powershell
python -m unittest discover -s tests -v
```

## Project layout

```text
UAV_Multispectral_VI_Generator/
├── main.py                   Tkinter interface
├── core/
│   ├── __init__.py
│   ├── indices.py            Formula implementations
│   ├── analytics.py          Streaming statistics and pixel sampling
│   └── processor.py          Windowed GeoTIFF processing and reporting
├── tests/
│   └── test_indices.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Next steps

A useful future addition would be **class-specific spectral signatures**: supply separate weed, crop, and soil polygons and compare their reflectance distributions. This would be more informative for weed detection than whole-field histograms alone. Another possible extension is multi-date index comparison, provided flight imagery is co-registered and radiometrically comparable.
