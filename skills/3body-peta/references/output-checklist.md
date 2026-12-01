# Output checklist (moved verbatim from SKILL.md lines 563-595)
## Output Checklist — Verify Before Responding

**All workflows:**
- [ ] Code is complete and runs top-to-bottom with no TODOs or missing variables
- [ ] "CHANGE THESE VALUES" section present (if non-coder audience)
- [ ] ArcGIS Pro import steps included
- [ ] Output meaning explained in plain English
- [ ] At least one customization tip offered
- [ ] Error handling included

**geemap / GEE workflows:**
- [ ] Dataset ID verified against `references/datasets-catalog.md`
- [ ] Cloud masking applied (for optical sensors)
- [ ] Scale parameter matches native resolution of dataset
- [ ] `.filterBounds(aoi)` applied before any heavy computation
- [ ] For large areas: batch export via Google Drive recommended

**leafmap workflows:**
- [ ] Correct import used (default `import leafmap` vs `leafmap.foliumap`)
- [ ] COG layers use `add_cog_layer()`, local rasters use `add_raster()`
- [ ] STAC searches have both bbox and datetime specified

**samgeo workflows:**
- [ ] GPU availability checked or CPU fallback noted
- [ ] `min_size` set to avoid thousands of tiny segments
- [ ] Vector export step included (mask alone is not final output)
- [ ] `model_version=2` (SamGeo2) used unless specifically requesting SAM1

**geoai workflows:**
- [ ] Package installed as `geoai-py` (not `geoai`) confirmed
- [ ] `tile_size` reduced if CUDA OOM errors expected
- [ ] Pre-trained model choice justified (dynamic_world vs esa_worldcover vs custom)
- [ ] `os.makedirs(output_dir, exist_ok=True)` present before any extraction
