# Getting Started — Setup Guide for All User Types

Choose your path based on your situation:

| Your situation | Go to |
|---------------|-------|
| First time, no coding experience | Section 1: Complete Beginner Setup |
| Have Python, new to GEE/geemap | Section 2: Intermediate Setup |
| Inside ArcGIS Pro | Section 3: ArcGIS Pro Setup |
| Want Google Colab (no install) | Section 4: Cloud Notebook Setup |
| VS Code user | Section 5: VS Code Setup |
| Something went wrong | Section 6: Troubleshooting |

---

## Section 1: Complete Beginner Setup (Recommended Path)

You need three things: a Google Earth Engine account, Python (via Anaconda), and geemap.

### Step 1 — Create a Google Earth Engine Account (Free)

1. Go to https://signup.earthengine.google.com
2. Sign in with a Google account
3. In the form: use "Research" or "Personal Projects" as purpose
4. Check your email — approval usually arrives within minutes to 2 days
5. Once approved, go to https://console.cloud.google.com
6. Click "Select a project" → "New Project" → give it any name
7. Once in the project, click the menu icon (☰) → APIs & Services → Library
8. Search for "Earth Engine API" → click it → click "Enable"
9. Copy your **Project ID** from the top bar (looks like: `my-project-123456`)

> You only do this once. The account is free forever for non-commercial use.

### Step 2 — Install Anaconda (Free Python Manager)

1. Go to https://anaconda.com/download
2. Download the installer for your operating system (Windows/Mac/Linux)
3. Run the installer — accept all defaults
4. After installation, open "Anaconda Prompt" (search it in Start Menu)

### Step 3 — Create a Clean Environment

In the Anaconda Prompt, type these commands one at a time:

```bash
# Create a new environment (keeps things separate and clean)
conda create -n geemap_env python=3.11 -y

# Activate it (you do this every time you open Anaconda Prompt)
conda activate geemap_env

# Install geemap (this also installs Google Earth Engine library)
conda install -c conda-forge geemap -y

# Optional but recommended: install additional useful packages
pip install matplotlib pandas geopandas
```

This takes 5–10 minutes. You see a lot of text — that's normal.

### Step 4 — Launch Jupyter Notebook

```bash
# Make sure you're still in the geemap_env environment
conda activate geemap_env

# Start Jupyter Notebook
jupyter notebook
```

A browser tab opens automatically. Click "New" → "Python 3 (ipykernel)" to create a notebook.

### Step 5 — First Authentication

In your first Jupyter notebook cell, paste and run:

```python
import ee
import geemap

# First time: this opens a browser tab asking you to log in
ee.Authenticate()

# Replace 'YOUR-PROJECT-ID' with the project ID you copied in Step 1
ee.Initialize(project='YOUR-PROJECT-ID')

print("✅ Connected to Google Earth Engine!")

# Test it — should show an interactive map
Map = geemap.Map()
Map.add_basemap('HYBRID')
Map
```

The authentication token is saved to your computer — you won't need to re-authenticate unless you switch machines.

### Step 6 — Your First Analysis

```python
# Test that everything works
Map = geemap.Map(center=[0, 20], zoom=4)

# Load a simple dataset (world population nighttime lights)
lights = ee.ImageCollection('NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG') \
    .filterDate('2023-01-01', '2023-02-01') \
    .select('avg_rad') \
    .median()

Map.addLayer(lights, {'min': 0, 'max': 60, 'palette': ['000000', 'ffff00', 'ffffff']},
             'Nighttime Lights')
Map
```

If you see lights from cities and no errors → **you're ready to go!**

---

## Section 2: Intermediate Setup (Have Python, New to GEE)

```bash
# If you already have Python/pip:
pip install geemap earthengine-api jupyter matplotlib pandas

# Or with conda:
conda install -c conda-forge geemap
```

Then authenticate:
```python
import ee
ee.Authenticate()
ee.Initialize(project='your-project-id')
```

---

## Section 3: ArcGIS Pro Python Setup

ArcGIS Pro ships with its own Python 3.x environment (`arcgispro-py3`). You can add geemap to it.

### Method A — Python Command Prompt (recommended for most users)
1. Open ArcGIS Pro
2. In the start menu or within ArcGIS Pro, find "Python Command Prompt"
3. Run: `pip install geemap --user`

### Method B — ArcGIS Pro Python Package Manager
1. ArcGIS Pro → Project tab → Python → Manage Packages
2. Search "geemap" → Install

### Method C — Clone the environment (safest, avoids conflicts)
```bash
# In ArcGIS Pro Python Prompt:
conda create --name geemap_arcgis --clone arcgispro-py3
conda activate geemap_arcgis
conda install -c conda-forge geemap -y
```
Then set ArcGIS Pro to use the cloned environment: Python → Manage Environments

### Using geemap in ArcGIS Pro Notebook
1. In ArcGIS Pro: Insert → New Notebook
2. The notebook runs inside ArcGIS Pro — arcpy is automatically available
3. Import both: `import arcpy; import geemap; import ee`
4. See `scripts/arcgis_bridge.py` for integration patterns

---

## Section 4: Google Colab (No Installation Required)

Google Colab is a free cloud Jupyter notebook — runs in your browser with no local install.

1. Go to https://colab.research.google.com
2. Create a new notebook
3. In the first cell, install geemap:

```python
!pip install geemap -q

import ee
import geemap

# Authenticate (will prompt you to log in)
ee.Authenticate()
ee.Initialize(project='YOUR-PROJECT-ID')

Map = geemap.Map()
Map
```

**Colab limitations:**
- Files are temporary — download exports before closing
- No GPU needed (GEE runs on Google's servers)
- Session times out after 12 hours of inactivity
- Free tier: 12GB RAM, reasonable CPU

---

## Section 5: VS Code Setup

```bash
# Terminal
conda create -n geemap_env python=3.11 -y
conda activate geemap_env
conda install -c conda-forge geemap jupyter ipykernel -y
python -m ipykernel install --user --name geemap_env

# In VS Code:
# 1. Install "Jupyter" extension from marketplace
# 2. Open a .ipynb file or Command Palette → "Create: New Jupyter Notebook"
# 3. Select kernel: geemap_env
```

---

## Section 6: Troubleshooting

### "Not registered" or "Not signed up for Earth Engine"
→ Your GEE account isn't approved yet. Check your email (including spam).
→ Re-apply at https://signup.earthengine.google.com if no email after 3 days.

### "Project not found" or project ID error
→ Go to https://console.cloud.google.com
→ Your project ID appears at the top of the page (not the project name — the ID)
→ Copy it exactly: usually looks like `my-project-123456`

### Authentication error in Colab or new machine
```python
# Force fresh authentication
import ee
ee.Authenticate(force=True)
ee.Initialize(project='your-project-id')
```

### "Module not found: geemap"
→ You're in the wrong Python environment.
```bash
conda activate geemap_env  # Then restart Jupyter
```

### Map doesn't appear in Jupyter Notebook
```bash
# Fix widget extension
jupyter nbextension enable --py widgetsnbextension --sys-prefix
# Then restart Jupyter completely (not just the kernel)
```

### Map appears but layers don't load
→ Usually a browser caching issue. Try:
- Shift+Refresh in browser
- Use Chrome or Firefox (Edge can have issues with geemap)

### Export hangs / never finishes
→ Area is too large for direct export. Use Google Drive export:
```python
task = ee.batch.Export.image.toDrive(image=result, ...)
task.start()
```

### ArcGIS Pro shows black raster after import
→ No statistics computed. Right-click layer → Properties → Symbology → Stretch → Estimate Statistics

### "Earth Engine quota exceeded"
→ You've hit the daily request limit for the free tier.
→ Wait 24 hours, or sign up for a commercial/research GEE account.

---

## Environment Checklist

Before starting any analysis, confirm:
- [ ] `conda activate geemap_env` (or your environment name) is active
- [ ] `import ee; import geemap` runs without errors
- [ ] `ee.Initialize(project='your-project-id')` succeeds
- [ ] A test `geemap.Map()` renders in Jupyter
- [ ] Output folder path exists and is writable
