# Machine Learning Classification with GEE + Geemap

GEE has built-in ML classifiers that run entirely server-side. No GPU needed, no data download. You define training samples, train the model, classify the whole image, and export — all in GEE's cloud.

---

## Classification Workflow Overview

```
1. Define AOI and load imagery (composite)
2. Select training bands / features
3. Collect training samples (labeled points or polygons)
4. Train the classifier
5. Classify the image
6. Validate accuracy (confusion matrix)
7. Export classified image
8. Post-process in ArcGIS Pro (filter, smooth, area stats)
```

---

## 1. SUPERVISED CLASSIFICATION — Random Forest (Recommended)

Random Forest is the best-performing and most robust classifier in GEE for land cover mapping. Use it as the default unless you have a specific reason to use another.

### Full supervised classification workflow

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
# CHANGE THESE
LOCATION    = 'Kampala, Uganda'
START_DATE  = '2023-01-01'
END_DATE    = '2023-12-31'
N_TREES     = 100        # Number of decision trees (100-200 recommended)
EXPORT_PATH = r'C:\Users\YourName\Downloads\land_cover_classified.tif'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(15000)

# Step 1: Build median composite with multiple indices as features
def mask_s2_clouds(image):
    qa = image.select('QA60')
    mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return image.updateMask(mask).divide(10000)

composite = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate(START_DATE, END_DATE) \
    .filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .map(mask_s2_clouds) \
    .median()

# Feature stack: bands + indices
ndvi  = composite.normalizedDifference(['B8', 'B4']).rename('NDVI')
ndwi  = composite.normalizedDifference(['B3', 'B8']).rename('NDWI')
ndbi  = composite.normalizedDifference(['B11', 'B8']).rename('NDBI')
bands = composite.select(['B2','B3','B4','B5','B6','B7','B8','B8A','B11','B12'])
features = bands.addBands([ndvi, ndwi, ndbi])

# Step 2: Define training samples
# OPTION A: Draw polygons manually in geemap and label them
# OPTION B: Define geometry points for each class (example below)
class_labels = {
    0: 'Water',
    1: 'Forest',
    2: 'Grassland',
    3: 'Cropland',
    4: 'Built-up',
    5: 'Bare soil'
}

# Example training points (replace with actual field data or digitized polygons)
water_pts    = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.5, 0.3]),  {'class': 0})])
forest_pts   = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.6, 0.25]),  {'class': 1})])
grass_pts    = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.55, 0.28]), {'class': 2})])
crops_pts    = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.52, 0.31]), {'class': 3})])
urban_pts    = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.58, 0.33]), {'class': 4})])
bare_pts     = ee.FeatureCollection([ee.Feature(ee.Geometry.Point([32.48, 0.22]), {'class': 5})])

# NOTE: Use at least 50-100 samples per class for reliable results
# Add more points by extending the FeatureCollections above

all_samples = water_pts.merge(forest_pts).merge(grass_pts) \
                       .merge(crops_pts).merge(urban_pts).merge(bare_pts)

# Step 3: Sample the composite at training points
training = features.sampleRegions(
    collection=all_samples,
    properties=['class'],
    scale=10,
    tileScale=4  # Use tileScale > 1 for large areas or many bands
)

# Step 4: Split training/validation (70/30)
training_data, validation_data = training.randomColumn('random').partition(
    proportion=0.7, key='random'
)

# Step 5: Train Random Forest classifier
classifier = ee.Classifier.smileRandomForest(
    numberOfTrees=N_TREES,
    variablesPerSplit=None,    # auto = sqrt(n_features)
    minLeafPopulation=1,
    bagFraction=0.5,
    maxNodes=None,
    seed=42
).train(
    features=training_data,
    classProperty='class',
    inputProperties=features.bandNames()
)

# Step 6: Classify the image
classified = features.classify(classifier)

# Step 7: Accuracy assessment
validated = validation_data.classify(classifier)
confusion_matrix = validated.errorMatrix('class', 'classification')

print("=== ACCURACY REPORT ===")
print(f"Overall Accuracy: {confusion_matrix.accuracy().getInfo():.4f}")
print(f"Kappa Coefficient: {confusion_matrix.kappa().getInfo():.4f}")
print("\nConsumers Accuracy (per class):", confusion_matrix.consumersAccuracy().getInfo())
print("Producers Accuracy (per class):", confusion_matrix.producersAccuracy().getInfo())

# Step 8: Visualize
COLORS = ['#419BDF', '#397D49', '#88B053', '#E49635', '#C4281B', '#A59B8F']
Map = geemap.Map()
Map.centerObject(aoi, zoom=11)
Map.addLayer(composite, {'bands':['B4','B3','B2'], 'min':0.02, 'max':0.25, 'gamma':1.4}, 'RGB')
Map.addLayer(classified, {'min': 0, 'max': 5, 'palette': COLORS}, 'Classification')

legend_dict = {name: COLORS[i] for i, name in class_labels.items()}
Map.add_legend(title='Land Cover Classes', legend_dict=legend_dict)

# Step 9: Export
geemap.ee_export_image(classified.toFloat(), filename=EXPORT_PATH, scale=10, region=aoi)
print(f"Exported: {EXPORT_PATH}")
Map
```

---

## 2. USING GEE TRAINING SAMPLE TOOLS (Interactive, for non-coders)

Geemap has a built-in training sample tool — no coding needed to digitize samples.

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# Load your composite first
composite = ...  # (build as above)

# Create the interactive map
Map = geemap.Map()
Map.addLayer(composite, {'bands':['B4','B3','B2'], 'min':0.02, 'max':0.25}, 'Satellite')

# Add the Training Sample Manager widget
# This lets you draw polygons and label them by class — no code needed
Map.add_training_sample_editor(
    labels=['Water', 'Forest', 'Grassland', 'Cropland', 'Built-up', 'Bare'],
    palette=['#419BDF', '#397D49', '#88B053', '#E49635', '#C4281B', '#A59B8F']
)

# When done drawing, export samples:
# Map.training_samples (ee.FeatureCollection)

Map
```

---

## 3. UNSUPERVISED CLASSIFICATION — k-means Clustering

Use when you do NOT have labeled training data. The algorithm finds natural groupings.

```python
import ee
import geemap

ee.Initialize(project='YOUR-PROJECT-ID')

# ============================================================
N_CLUSTERS  = 8    # Number of spectral clusters to find
LOCATION    = 'Mekong Delta, Vietnam'
# ============================================================

aoi = geemap.geocode(LOCATION).geometry().buffer(20000)

composite = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
    .filterDate('2023-01-01', '2023-12-31') \
    .filterBounds(aoi) \
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
    .map(lambda img: img.divide(10000)) \
    .median() \
    .select(['B2','B3','B4','B8','B11'])

# Train k-means on a random sample of pixels
training = composite.sample(
    region=aoi,
    scale=30,
    numPixels=5000,  # Increase for better clustering (up to ~50000)
    seed=42
)

clusterer = ee.Clusterer.wekaKMeans(nClusters=N_CLUSTERS).train(training)
clustered = composite.cluster(clusterer)

# Visualize — assign your own colors
Map = geemap.Map()
Map.centerObject(aoi, zoom=10)
Map.addLayer(composite, {'bands':['B4','B3','B2'], 'min':0.02, 'max':0.25}, 'RGB')
Map.addLayer(clustered, {
    'min': 0, 'max': N_CLUSTERS - 1,
    'palette': ['#e41a1c','#377eb8','#4daf4a','#984ea3',
                '#ff7f00','#a65628','#f781bf','#999999'][:N_CLUSTERS]
}, f'K-means Clusters (k={N_CLUSTERS})')

Map
```

**After clustering**: Inspect each cluster in the map and manually label them (cluster 0 = water, cluster 3 = forest, etc.). Then reclassify the output.

---

## 4. SUPPORT VECTOR MACHINE (SVM)

Use SVM when you have clear class boundaries and a smaller training dataset.

```python
svm_classifier = ee.Classifier.libsvm(
    kernelType='RBF',       # Radial Basis Function — default, works well
    gamma=None,              # auto
    cost=10,                 # Regularization parameter — increase for noisy data
    decision_procedure='Voting'
).train(
    features=training_data,
    classProperty='class',
    inputProperties=features.bandNames()
)

classified_svm = features.classify(svm_classifier)
```

---

## 5. MULTI-DATE CLASSIFICATION (Change Detection via Classification)

Classify two time periods and compare class-by-class transitions:

```python
# Classify year 1 and year 2
classified_2015 = features_2015.classify(classifier)
classified_2023 = features_2023.classify(classifier)

# Encode transitions: 10*from_class + to_class
# e.g., 16 = was built(1), became built(6) = no change; 40 = was forest(4), became bare(0)
change_map = classified_2015.multiply(10).add(classified_2023)

# Identify forest to built-up conversion (class 1 → class 4)
forest_to_urban = change_map.eq(14)  # 1×10 + 4 = 14

print("Area converted from forest to urban (km²):")
area = forest_to_urban.multiply(ee.Image.pixelArea()) \
    .reduceRegion(ee.Reducer.sum(), aoi, 10).get('classification')
print(ee.Number(area).divide(1e6).getInfo())
```

---

## 6. FEATURE IMPORTANCE (Random Forest)

After training, check which bands/indices matter most:

```python
importance = classifier.explain().get('importance').getInfo()
import pandas as pd
import matplotlib.pyplot as plt

df = pd.DataFrame.from_dict(importance, orient='index', columns=['importance'])
df = df.sort_values('importance', ascending=True)

df.plot(kind='barh', figsize=(8, 6), legend=False)
plt.xlabel('Feature Importance (Gini Impurity Reduction)')
plt.title('Random Forest Feature Importance')
plt.tight_layout()
plt.savefig('feature_importance.png', dpi=150)
```

---

## 7. EXPORTING AND POST-PROCESSING IN ARCGIS PRO

### Export classified raster
```python
geemap.ee_export_image(
    classified.toByte(),     # Integer classes = byte type (saves space)
    filename='classified.tif',
    scale=10,
    region=aoi,
    crs='EPSG:4326'
)
```

### In ArcGIS Pro after import:
1. **Raster to Polygon**: Geoprocessing → Raster to Polygon → simplify for vector output
2. **Reclassify**: Spatial Analyst → Reclassify → merge or rename classes
3. **Majority Filter**: Spatial Analyst → Generalization → Majority Filter — removes salt-and-pepper noise
4. **Boundary Clean**: Spatial Analyst → Generalization → Boundary Clean — smooths class boundaries
5. **Tabulate Area**: Spatial Analyst → Zonal → Tabulate Area → gets area per class per zone

---

## Accuracy Guidelines

| Overall Accuracy | Kappa | Interpretation |
|-----------------|-------|----------------|
| > 90% | > 0.85 | Excellent — publication quality |
| 80–90% | 0.65–0.85 | Good — suitable for most applications |
| 70–80% | 0.40–0.65 | Acceptable — note limitations |
| < 70% | < 0.40 | Poor — review training data quality |

**Common causes of low accuracy:**
- Too few training samples (< 30 per class) → add more samples
- Spectrally similar classes (e.g., crops vs. grassland) → add phenology bands or seasonal features
- Mixed pixels in training data (polygon overlaps class boundaries) → use smaller, purer polygons
- Cloud contamination in composite → tighten cloud filter or use longer date range
- Wrong scale for sampling → match scale to dataset native resolution
