# **Bangkok Sidewalk Accessibility Intelligence: Phase 0 and Phase 1 Feasibility and Data Discovery Report**

## **Urban Context and Accessibility Standards**

The Bangkok Metropolitan Administration (BMA) presides over a highly complex urban morphology historically dominated by vehicular traffic. Recent strategic shifts reflect a growing commitment to pedestrian accessibility, as evidenced by the BMA's initiative to revamp over 700 kilometers of sidewalks across 16 pilot routes, expanding to 60 routes by 20251. Measuring pedestrian accessibility within this environment requires aligning data discovery with the explicit engineering and legal standards governing Thai urban infrastructure.  
The baseline ground truth for accessibility is defined by the Ministry of Social Development and Human Security's Ministerial Regulation B.E. 2548 (2005) and its amendment B.E. 2564 (2021)3. These regulations establish universal design parameters: a minimum unobstructed sidewalk width of 1.50 to 1.60 meters, and a maximum ramp slope (gradient) of 1:12 for any elevation difference exceeding 1.3 centimeters4. Ramps must feature slip-resistant surfaces, tactile paving (Braille blocks) at transitions, and must not incorporate vertical storm drain grates that trap mobility aids3.  
Further augmenting these national standards, the BMA introduced ten specific sidewalk design mandates in 2024\. These include lowering the standard curb height from 18.5 centimeters to a 10-centimeter reinforced concrete profile, leveling building entrances with the sidewalk surface, altering drainage channels from vertical to horizontal configurations, and utilizing porous asphalt for tree enclosures to expand the traversable width1. An intelligent, data-driven system designed to evaluate pedestrian accessibility must calibrate its computer vision (CV) and Geographic Information System (GIS) extractions against these precise geometric and topological thresholds.

## **Primary Data Source Assessment**

To facilitate this project, a foundational audit of available public datasets, crowdsourced platforms, and administrative geospatial repositories is required. The following sources constitute the primary data architecture for the proposed system.

| Organization | Exact URL / Endpoint | Data Contained | Access Method | Licensing | Usability for Project |
| :---- | :---- | :---- | :---- | :---- | :---- |
| **Mapillary (Meta)** | https://graph.mapillary.com | Global street-level imagery, 3D point clouds, sequence data, and EXIF metadata (camera height, pitch, focal length)9. | REST API | CC-BY-SA (Imagery) | Extremely High. Provides the visual raw material for all computer vision width and slope estimations. |
| **Mapillary (Meta)** | https://tiles.mapillary.com/maps/vtp/mly\_map\_feature\_point/2/{z}/{x}/{y} | Pre-computed geospatial points for 42 map features (poles, hydrants) and 1,500 traffic signs10. | Vector Tiles API | CC-BY-SA | Extremely High. Bypasses the need to train CV models for static obstacles. |
| **Mapillary / Cityscapes** | https://huggingface.co/datasets/mapillary\_vistas ; https://www.cityscapes-dataset.com/ | Mapillary Vistas 2.0 (25k images, 124 classes) and Cityscapes (5k images, 19 classes) offering dense pixel semantic segmentation13. | Direct Download | Non-commercial academic research15 | High. Essential ground truth for training or fine-tuning sidewalk segmentation models. |
| **OpenStreetMap (OSM)** | http://overpass-api.de/api/interpreter | Topological mapping of highway=footway, highway=crossing, highway=steps, kerb=\*18. | Overpass QL API | Open Database License (ODbL) | Extremely High. Provides the foundational routing graph and continuity metrics. |
| **BMA / NECTEC** | https://bangkok.traffy.in.th/ | Over 1.4 million crowdsourced civic complaints regarding floods, blocked sidewalks, and infrastructure damage20. | Web Portal / JSON REST API | Public Open Data | High. Offers highly accurate, real-time spatial point data for dynamic obstructions. |
| **BMA GIS Portal** | https://bmagis.bangkok.go.th/portal/home | Official administrative boundaries, land use zoning, and district-level risk maps23. | ArcGIS REST Services | Public Open Data | Moderate. Useful for macro-level context but lacks micro-scale sidewalk geometries. |
| **Urban Design and Development Center (UddC)** | http://goodwalk.org (Data portal inactive, methodology available via published reports) | GoodWalk Thailand spatial methodologies, hawker stall mappings, and walkability indexes25. | Academic publications | Varies | Moderate. Provides crucial ground-truth validation for sidewalk width and vendor density. |
| **Digital Government Development Agency (DGA)** | https://data.go.th | Over 2,900 open government datasets, including lists of Tambons, educational facilities, and environmental zones27. | JSON/CSV API | Public Open Data | Low to Moderate. Limited direct sidewalk geometry, but useful for point-of-interest mapping. |
| **ESA / GISTDA** | https://dataspace.copernicus.eu ; https://datacube.gistda.or.th | Copernicus DEM GLO-30 and GISTDA Data Cube offering 30-meter resolution elevation grids30. | WCS / Direct Download | Free / Public | Low. 30-meter pixels are too coarse to calculate sidewalk cross-slopes. |

## **Comprehensive Feasibility and Data Discovery: 12 Accessibility Targets**

The feasibility of extracting specific pedestrian accessibility metrics requires evaluating the interplay between direct computer vision inference on street-level imagery and spatial querying of existing GIS networks. The following analysis exhaustively evaluates the twelve specified targets against fifteen data discovery parameters.

### **Target 1: Sidewalk Exists / Does Not Exist**

Determining the binary existence of a sidewalk is highly feasible and forms the foundation of this intelligence system. From a computer vision perspective, identifying sidewalk presence realistically relies on semantic segmentation models trained on street-level imagery.

* **GIS Derivation:** Highly derivable via OpenStreetMap topology using keys such as highway=footway or footway=sidewalk alongside corresponding vehicular roads19.  
* **Public Datasets:** Mapillary Vistas 2.0 and Cityscapes provide the definitive training data, while the OSM Overpass API provides the vector basemap.  
* **Sources/URLs:** https://huggingface.co/datasets/mapillary\_vistas, https://www.cityscapes-dataset.com/, http://overpass-api.de/api/interpreter13.  
* **Geographic Coverage:** Mapillary and OSM offer global coverage, heavily indexing the Bangkok Metropolitan Area.  
* **Temporal Coverage:** Mapillary imagery spans from approximately 2013 to the present; OSM reflects the current consensus state.  
* **Spatial Resolution:** Pixel-level accuracy for CV; variable sub-meter to multi-meter accuracy for OSM depending on contributor precision.  
* **Data Format:** PNG masks (images), GeoJSON/XML (GIS).  
* **Licensing:** Mapillary Vistas and Cityscapes are restricted to non-commercial academic research; OSM utilizes the ODbL15.  
* **Historical Availability:** Mapillary allows time-series querying by capture date9.  
* **Ground Truth:** Abundant existing ground truth via Vistas 2.0 (contains a specific sidewalk polygon class)13.  
* **Manual Annotation:** None required. Off-the-shelf segmentation models (e.g., Mask2Former) trained on these datasets perform this task robustly34.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Street-level imagery coverage in Bangkok suffers from spatial sparsity in narrow, informal alleys (sois) where vehicle-mounted cameras cannot navigate.

### **Target 2: Sidewalk Continuity / Gaps**

Detecting spatial continuity and identifying gaps in pedestrian infrastructure is inherently a network topology problem, best addressed through GIS rather than isolated image frames.

* **Image Detection Feasibility:** Low to Medium. While an image sequence can show a sidewalk ending, mathematically defining a "gap" requires spatial context beyond a single frame's field of view.  
* **GIS Derivation:** Highly derivable. Routing algorithms can traverse the OSM highway=footway graph to identify broken edges or disconnected sub-graphs19.  
* **Public Datasets:** OpenStreetMap.  
* **Sources/URLs:** http://overpass-api.de/api/interpreter.  
* **Geographic Coverage:** Full BMA coverage.  
* **Temporal Coverage:** Real-time database state.  
* **Spatial Resolution:** Vector edge accuracy.  
* **Data Format:** GeoJSON.  
* **Licensing:** ODbL.  
* **Historical Availability:** Possible via OSM historical planet dumps, though computationally heavy.  
* **Ground Truth:** Implicit in the network graph.  
* **Manual Annotation:** None required. The metric is algorithmically derived.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Systemic under-mapping in OSM. A missing edge in the database may be flagged by the algorithm as a physical "gap" in the sidewalk, when in reality, it is simply missing data.

### **Target 3: Blocked Walkway**

Blocked walkways are a severe accessibility barrier in Bangkok. Detecting them requires fusing direct object detection with crowdsourced civic intelligence.

* **Image Detection Feasibility:** High. By layering bounding boxes of detected objects (e.g., construction materials, debris) over the semantic mask of the sidewalk, blockages can be geometrically calculated.  
* **GIS Derivation:** Derivable via dynamic point data from municipal complaint systems.  
* **Public Datasets:** Traffy Fondue API and Mapillary Vistas 2.0 (for training object detectors on barriers and static objects)13.  
* **Sources/URLs:** https://bangkok.traffy.in.th/20.  
* **Geographic Coverage:** Bangkok's 50 districts.  
* **Temporal Coverage:** 2022 to present (Traffy Fondue implementation)37.  
* **Spatial Resolution:** Exact GPS coordinates (latitude/longitude) of the reported issue.  
* **Data Format:** JSON API payloads featuring ticketID, coords, and issue categories36.  
* **Licensing:** Public Open Data.  
* **Historical Availability:** Full historical logs available via the API.  
* **Ground Truth:** Weak. Traffy Fondue provides human-reported points, but confirming the visual extent requires CV on recent street imagery.  
* **Manual Annotation:** Low. Pre-trained object detectors may require minor fine-tuning for Bangkok-specific debris.  
* **Annotation Difficulty:** Low.  
* **Major Limitations:** Self-selection bias. Research indicates that Traffy Fondue complaints are disproportionately generated in high-density, affluent commercial zones, leading to data deficits in lower-income areas37.

### **Target 4: Parked Vehicles on Sidewalks**

Vehicular encroachment on pedestrian space is a chronic issue in Bangkok. Detection is highly realistic using established deep learning paradigms.

* **Image Detection Feasibility:** Very High. Object detection and panoptic segmentation models reliably identify vehicles. Calculating the pixel intersection between a vehicle mask and a sidewalk mask yields an immediate encroachment flag.  
* **GIS Derivation:** Low. Parking is a transient event unsuitable for static map databases.  
* **Public Datasets:** Mapillary Vistas 2.0 and Cityscapes14.  
* **Sources/URLs:** https://huggingface.co/datasets/mapillary\_vistas.  
* **Geographic Coverage:** Global baseline; inference run on BMA street imagery.  
* **Temporal Coverage:** Bound to the specific capture timestamp of the image.  
* **Spatial Resolution:** Pixel-level bounding boxes.  
* **Data Format:** PNG masks / JSON bounding box coordinates.  
* **Licensing:** Non-commercial academic.  
* **Historical Availability:** Tied to the timestamp of Mapillary sequence updates.  
* **Ground Truth:** Extremely robust. Vistas 2.0 contains nearly 150,000 annotated car instances13.  
* **Manual Annotation:** None required. Off-the-shelf models are sufficient.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Temporal decay. A vehicle detected in a 2023 Mapillary image provides zero actionable intelligence regarding sidewalk accessibility in 2026\. The data reflects a historical probability of parking violations rather than real-time conditions.

### **Target 5: Street Vendors / Stalls**

Street vendors represent a foundational pillar of Bangkok's informal economy and a primary consumer of pedestrian space25. Detecting them presents the project's most significant technical hurdle.

* **Image Detection Feasibility:** Low to Medium. Standard CV datasets lack a dedicated "street food cart" or "hawker stall" class. Models frequently misclassify these entities due to severe visual occlusion caused by clustered pedestrians and overlapping umbrellas.  
* **GIS Derivation:** Medium. The BMA regulates specific vendor zones, and the UddC GoodWalk project maps hawker stalls near transit hubs and fresh markets25.  
* **Public Datasets:** Traffy Fondue (complaint category for street vendors), BMA Open Data, GoodWalk reports20.  
* **Sources/URLs:** https://data.bangkok.go.th/43.  
* **Geographic Coverage:** Specific commercial arteries and transit nodes (e.g., Siam, Pathumwan, Bang Kapi)45.  
* **Temporal Coverage:** Administrative records are periodically updated; Traffy Fondue is real-time.  
* **Spatial Resolution:** Zonal polygons or point data.  
* **Data Format:** Shapefiles, JSON.  
* **Licensing:** Public Open Data.  
* **Historical Availability:** Administrative snapshots.  
* **Ground Truth:** Non-existent for computer vision purposes.  
* **Manual Annotation:** High.  
* **Annotation Difficulty:** High. Researchers must curate a custom dataset by manually drawing bounding boxes around complex, visually chaotic street carts in hundreds of Bangkok images.  
* **Major Limitations:** The fluid, informal nature of the vendor economy means stalls expand and contract throughout the day, defying static mapping and complicating point-in-time image analysis.

### **Target 6: Other Pedestrian Obstacles**

This target encompasses rigid, permanent infrastructure such as utility poles, fire hydrants, and signage that reduce effective sidewalk width.

* **Image Detection Feasibility:** High, but raw inference is unnecessary.  
* **GIS Derivation:** High. Pre-computed API data acts as a dynamic GIS layer.  
* **Public Datasets:** Mapillary API v4 Vector Tiles.  
* **Sources/URLs:** tiles.mapillary.com/maps/vtp/mly\_map\_feature\_point/2/{z}/{x}/{y}9.  
* **Geographic Coverage:** Full BMA where Mapillary sequences exist.  
* **Temporal Coverage:** Continuously updated via crowd-sourced imagery processing.  
* **Spatial Resolution:** Sub-meter point coordinates derived via 3D triangulation from multiple images11.  
* **Data Format:** Vector Tiles (MVT) / GeoJSON point features47.  
* **Licensing:** CC-BY-SA (Requires attribution to Mapillary)12.  
* **Historical Availability:** Available via timestamp filtering in the API (start\_first\_seen\_at)9.  
* **Ground Truth:** Pre-validated by Mapillary's internal models.  
* **Manual Annotation:** None required.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Accuracy depends entirely on the density of the underlying image sequences. Sparse imagery leads to poor triangulation and inaccurate obstacle coordinates11.

### **Target 7: Stairs**

Stairs represent absolute barriers for wheelchair users and severe impediments for the elderly, demanding precise spatial cataloging49.

* **Image Detection Feasibility:** Medium. Datasets like Cityscapes contain "structures" but lack fine-grained stair annotations14.  
* **GIS Derivation:** Very High. OpenStreetMap possesses dedicated topological tags for this infrastructure.  
* **Public Datasets:** OpenStreetMap.  
* **Sources/URLs:** http://overpass-api.de/api/interpreter.  
* **Geographic Coverage:** Global / Bangkok.  
* **Temporal Coverage:** Current database state.  
* **Spatial Resolution:** Vector accuracy (lines/polygons).  
* **Data Format:** XML / JSON / GeoJSON.  
* **Licensing:** ODbL.  
* **Historical Availability:** Retrievable via OSM history.  
* **Ground Truth:** High reliability in mapped areas.  
* **Manual Annotation:** None required.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** While pedestrian overpasses (skywalks) and major transit stations are perfectly mapped, stairs in secondary residential alleys connecting minor elevation changes are chronically under-mapped in OSM.

### **Target 8: Curb Ramps**

The presence of compliant curb ramps (1:12 slope, 10cm transitions, tactile paving) is mandated by B.E. 2564 and recent BMA directives1.

* **Image Detection Feasibility:** Medium. Mapillary Vistas 2.0 includes a "curb cut" class; however, academic evaluations reveal this category is overly broad and frequently misclassifies private vehicle driveways as pedestrian ramps50.  
* **GIS Derivation:** Low. While OSM supports the kerb=lowered and tactile\_paving=yes tags, micro-mapping at this level of detail is exceedingly rare in Bangkok19.  
* **Public Datasets:** Mapillary imagery for raw data.  
* **Sources/URLs:** https://graph.mapillary.com (to pull images near intersections).  
* **Geographic Coverage:** Street intersections across BKK.  
* **Temporal Coverage:** Image capture date.  
* **Spatial Resolution:** Pixel-level.  
* **Data Format:** JPEG.  
* **Licensing:** CC-BY-SA.  
* **Historical Availability:** Dependent on image updates.  
* **Ground Truth:** Weak. Existing datasets fail to differentiate between a driveway and an ADA-compliant ramp.  
* **Manual Annotation:** Moderate to High.  
* **Annotation Difficulty:** Moderate. Researchers must manually label a custom dataset focusing specifically on Bangkok intersections, teaching the model to identify tactile paving and gentle slopes.  
* **Major Limitations:** Heavy reliance on custom training data. Furthermore, evaluating the precise 1:12 slope of a ramp from a 2D image introduces severe perspective distortion errors.

### **Target 9: Excessive Slope**

Identifying excessive longitudinal or cross-slope is the most computationally sophisticated target.

* **Image Detection Feasibility:** Medium to High, requiring Monocular Depth Estimation (MDE).  
* **GIS Derivation:** Extremely Low. Satellite Digital Elevation Models (DEMs) like the Copernicus GLO-30 offer 30-meter pixels31. These represent Digital Surface Models (measuring the tops of buildings and trees) and possess vertical errors of ±4 meters52. They are mathematically incapable of determining the gradient of a 1.5-meter-wide sidewalk.  
* **Public Datasets:** Raw Mapillary images combined with MDE foundation models (e.g., DepthAnything V2, ZoeDepth)54.  
* **Sources/URLs:** https://graph.mapillary.com/{image\_id}?fields=camera\_parameters,computed\_geometry10.  
* **Geographic Coverage:** Wherever high-quality imagery exists.  
* **Temporal Coverage:** Image capture date.  
* **Spatial Resolution:** Depth arrays matching image resolution.  
* **Data Format:** Depth maps / 3D Point Clouds.  
* **Licensing:** Model-dependent (DepthAnything V2 is open for research).  
* **Historical Availability:** N/A.  
* **Ground Truth:** None exists for Bangkok sidewalks.  
* **Manual Annotation:** High (Physical calibration required).  
* **Annotation Difficulty:** High.  
* **Major Limitations:** MDE utilizes camera intrinsics (focal length) and extrinsics (height, pitch) to deproject 2D pixels into a 3D coordinate space57. Even a 1-degree error in estimating the camera's pitch angle severely distorts the resulting depth map, leading to wildly inaccurate slope calculations57. Accurate execution requires robust perspective field estimation.

### **Target 10: Pedestrian Crossing Availability**

Mapping the existence of crosswalks is highly efficient due to existing crowdsourced and computational resources.

* **Image Detection Feasibility:** High, but redundant due to pre-existing APIs. Mapillary Vistas 2.0 includes semantic classes for "crosswalk \- plain" and road markings13.  
* **GIS Derivation:** Very High.  
* **Public Datasets:** Mapillary API v4 Vector Tiles and OpenStreetMap.  
* **Sources/URLs:** tiles.mapillary.com/maps/vtp/mly\_map\_feature\_traffic\_sign/2/{z}/{x}/{y} (for crossing signs) and Overpass API (highway=crossing)10.  
* **Geographic Coverage:** Full BMA.  
* **Temporal Coverage:** Rolling updates.  
* **Spatial Resolution:** Node/Point coordinates.  
* **Data Format:** GeoJSON / MVT.  
* **Licensing:** CC-BY-SA / ODbL.  
* **Historical Availability:** Yes, via API timestamps and OSM history.  
* **Ground Truth:** Highly reliable.  
* **Manual Annotation:** None required.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Formal datasets strictly capture painted or signaled crosswalks. In Bangkok, pedestrians frequently rely on mid-block, informal crossing points driven by spatial necessity, which remain entirely unmapped by these systems.

### **Target 11: Road Crossing Difficulty**

Crossing difficulty cannot be observed in a single frame; it is a composite accessibility index derived from geometric and traffic variables.

* **Image Detection Feasibility:** Low.  
* **GIS Derivation:** High. By querying OSM for the road classification (highway=primary, secondary) and the number of lanes (lanes=\*), the system can estimate the physical crossing distance and vehicular speed limits19.  
* **Public Datasets:** OpenStreetMap; GoodWalk Thailand methodology reports25.  
* **Sources/URLs:** http://overpass-api.de/api/interpreter.  
* **Geographic Coverage:** Full BMA road network.  
* **Temporal Coverage:** Current state.  
* **Spatial Resolution:** Edge/Way segments.  
* **Data Format:** GeoJSON.  
* **Licensing:** ODbL.  
* **Historical Availability:** N/A.  
* **Ground Truth:** Implicit in topological data.  
* **Manual Annotation:** None required.  
* **Annotation Difficulty:** Not applicable.  
* **Major Limitations:** Static spatial metrics cannot account for dynamic traffic volumes, time-of-day variations, or the systemic lack of vehicular compliance with pedestrian right-of-way laws in Bangkok.

### **Target 12: Sidewalk Width Where Measurable**

The BMA mandates a standard sidewalk width of 1.5 to 2.0 meters, with high-density areas extending up to 4.2 meters46. Measuring this compliance from 2D imagery is a pinnacle computer vision challenge.

* **Image Detection Feasibility:** High, utilizing a multi-stage pipeline. A semantic segmentation model (e.g., SAM or Mask2Former) first isolates the sidewalk pixels34. Subsequently, a Monocular Depth Estimation (MDE) model generates a dense metric depth map55.  
* **GIS Derivation:** Low. Width tags (width=\*) exist in OSM but are almost never utilized by contributors in Thailand.  
* **Public Datasets:** Mapillary imagery \+ DepthAnything V255.  
* **Sources/URLs:** https://graph.mapillary.com10.  
* **Geographic Coverage:** Where clear imagery exists without severe pedestrian occlusion.  
* **Temporal Coverage:** Image capture date.  
* **Spatial Resolution:** Centimeter-level in the immediate foreground.  
* **Data Format:** Float arrays (depth maps) converted to metric distances.  
* **Licensing:** Varies by model implementation.  
* **Historical Availability:** N/A.  
* **Ground Truth:** Baseline data available via UddC GoodWalk manual surveys25.  
* **Manual Annotation:** Moderate. The system requires a validation dataset of manually measured sidewalks to calculate the mean absolute error of the depth estimator.  
* **Annotation Difficulty:** Moderate.  
* **Major Limitations:** Perspective distortion. The accuracy of MDE degrades exponentially as the distance from the camera increases57. Width measurements are only mathematically reliable in the immediate foreground of the image (within 3-5 meters of the camera lens).

## **Synthesis A: Target Feasibility Matrix**

The following table synthesizes the technical pathways required to extract the twelve accessibility targets, prioritizing automated derivation over manual labor.

| Target | CV Feasibility | GIS Feasibility | Primary Dataset/Source | Manual Annotation Needed |
| :---- | :---- | :---- | :---- | :---- |
| **1\. Sidewalk exists** | High (Segmentation) | High (Topology) | Mapillary Vistas 2.0 / OSM | None |
| **2\. Sidewalk continuity** | Low (Single frame) | High (Graph Routing) | OpenStreetMap (Overpass) | None |
| **3\. Blocked walkway** | High (Object Detection) | High (Complaint Data) | Traffy Fondue / Mapillary | Low (Fine-tuning) |
| **4\. Parked vehicles** | High (Object Detection) | Low (Dynamic Event) | Mapillary Vistas 2.0 / Cityscapes | None |
| **5\. Street vendors** | Low (Severe Occlusion) | Medium (Zonal mapping) | GoodWalk UddC / Traffy Fondue | High |
| **6\. Other obstacles** | High (Pre-computed) | High (Node mapping) | Mapillary API v4 Vector Tiles | None |
| **7\. Stairs** | Medium (Segmentation) | High (OSM Tagging) | OpenStreetMap (highway=steps) | None |
| **8\. Curb ramps** | Medium (Class ambiguity) | Low (Sparsely mapped) | Mapillary Images / Custom CV | Moderate |
| **9\. Excessive slope** | Medium (MDE Math) | Low (DEM too coarse) | Mapillary \+ DepthAnything V2 | High (Calibration) |
| **10\. Crossings exist** | High (Pre-computed) | High (OSM Tagging) | Mapillary API v4 / OSM | None |
| **11\. Crossing difficulty** | Low (Composite) | High (Derived Metric) | OSM (lanes=\*) / GoodWalk | None |
| **12\. Sidewalk width** | High (MDE \+ Projection) | Low (Rarely mapped) | Mapillary \+ DepthAnything V2 | Moderate (Validation) |

## **Synthesis B: Strongest Available Dataset Combination**

The optimal architecture for this project abandons monolithic datasets in favor of a multimodal fusion strategy. No single platform can capture the geometric, topological, and dynamic realities of Bangkok's sidewalks. The strongest combination merges crowdsourced GIS topologies, civic complaint JSON payloads, and pre-computed computer vision vector tiles.

| Organization | Dataset / Service | Core Functionality & Usability |
| :---- | :---- | :---- |
| **Mapillary** | API v4 Vector Tiles | Bypasses raw CV inference by providing millions of pre-computed point coordinates for static obstacles (poles, hydrants) and traffic signs10. |
| **OpenStreetMap** | Overpass API | Delivers the foundational geospatial routing graph. Essential for deriving network-level metrics like continuity, crossing difficulty, and stair locations18. |
| **BMA / NECTEC** | Traffy Fondue API | Ingests real-time, ground-truth spatial data regarding dynamic blockages and street vendor encroachments, mitigating the temporal decay of street imagery20. |
| **Mapillary / Meta** | Vistas 2.0 Dataset | Serves as the premier training resource for fine-tuning segmentation models for sidewalk existence and vehicle detection due to its 124 fine-grained classes13. |
| **UddC** | GoodWalk Methodologies | Provides the academic baseline and weighting algorithms to construct composite metrics for crossing difficulty and walkability scores25. |

## **Synthesis C: Direct Computer-Vision Detections**

The targets most suited for direct computer vision processing are those requiring pixel-level semantic understanding or spatial deprojection of street-level imagery.

* **Target 1 (Sidewalk Exists):** Semantic segmentation models easily parse pavement pixels.  
* **Target 4 (Parked Vehicles):** Pre-trained object detectors natively recognize vehicular classes with near-perfect accuracy13.  
* **Target 9 (Excessive Slope) and Target 12 (Sidewalk Width):** These rely on Monocular Depth Estimation (MDE). By combining semantic masks with dense metric depth maps and extracting camera intrinsics (focal length, camera height), the 2D image is deprojected into a 3D point cloud, allowing geometric calculations of the sidewalk's physical dimensions and gradient56.

## **Synthesis D: GIS-Derived Targets**

Targets dependent on static topology or pre-existing infrastructure mappings should bypass computationally expensive CV inference and query GIS databases directly.

* **Target 6 (Other Pedestrian Obstacles):** Mapillary API v4 vector tiles serve pre-computed coordinates for utility poles and streetlights10.  
* **Target 7 (Stairs) and Target 10 (Pedestrian Crossings):** OpenStreetMap Overpass QL queries (highway=steps, highway=crossing) retrieve exhaustive vector data for these features instantly19.

## **Synthesis E: Derived / Network-Level Metrics**

Certain accessibility targets emerge only from the mathematical interaction of multiple spatial variables and cannot be observed in isolated data points.

* **Target 2 (Sidewalk Continuity):** Requires analyzing the OSM topological graph to identify disconnected sub-graphs or abrupt edge terminations.  
* **Target 11 (Road Crossing Difficulty):** A composite index calculated by fusing road width estimations (via OSM lanes=\*), crossing point density, and traffic classifications to evaluate pedestrian exposure time and risk19.

## **Synthesis F: Targets Requiring Manual Annotation**

While foundation models eliminate broad annotation requirements, the unique morphology of Bangkok necessitates targeted human intervention.

* **Target 5 (Street Vendors):** Standard datasets lack street food cart classes13. Researchers must manually draw bounding boxes across highly occluded, chaotic market scenes to train a custom detector.  
* **Target 8 (Curb Ramps):** Existing "curb cut" labels frequently capture non-compliant driveways50. Manual annotation is required to train a classifier to identify the 1:12 slope and tactile paving mandated by B.E. 25644.  
* **Target 9 (Excessive Slope) & Target 12 (Width):** While MDE models predict depth automatically, rigorous manual field validation using inclinometers and physical tape measures is required to calibrate the mathematical deprojection formulas and calculate the mean absolute error56.

## **Synthesis G: The Biggest Data Gaps**

The execution of this intelligence system is constrained by three profound data deficits. First, the absence of micro-topographic elevation data is critical. Global DEMs (e.g., Copernicus GLO-30) feature 30-meter resolutions that map building canopies, rendering them mathematically useless for calculating the cross-slope of a 1.5-meter sidewalk31. This forces total reliance on complex, highly sensitive MDE camera deprojections57.  
Second, the temporal decay of street-level imagery severely limits the detection of dynamic obstacles (parked cars, vendors). An image captured in 2022 cannot reflect current accessibility. Finally, civic data sources like Traffy Fondue suffer from pronounced socioeconomic reporting bias. Middle-to-high-income commercial districts generate vast amounts of complaint data, while low-income peripheries remain unreported "data deserts," potentially skewing the system's assessment of where accessibility interventions are most needed37.

## **Synthesis H: Realistic MVP for One Student**

Given computational, temporal, and labor constraints, a single student researcher should avoid training multi-million parameter segmentation models from scratch or attempting city-wide slope deprojections. The Minimum Viable Product (MVP) must focus on data fusion using existing APIs to build a "Pedestrian Obstruction and Network Continuity Dashboard" for a specific, high-density transit corridor (e.g., the Asok or Siam districts)1.  
**The MVP Workflow:**

> 1. **Network Foundation (Python \+ Overpass API):** Write a Python script to query the Overpass API for all highway=footway, highway=steps, and highway=crossing geometries within the target bounding box. Output as GeoJSON33.  
> 2. **Static Obstacle Integration (Mapillary API):** Query the Mapillary API v4 vector tiles endpoint (mly\_map\_feature\_point) to extract the pre-computed coordinates of all utility poles and signage along the extracted footways10.  
> 3. **Dynamic Obstruction Mapping (Traffy Fondue API):** Parse the Traffy Fondue JSON payloads for the specific district. Filter the ticketID strings for categories relating to blocked sidewalks and street vendors, mapping these points over the OSM network to highlight historical obstruction hotspots21.  
> 4. **Targeted Computer Vision Demonstration:** Select 50-100 Mapillary images representing a specific stretch of the corridor. Utilize an off-the-shelf implementation of DepthAnything V2 to process these images, demonstrating the extraction of metric depth maps to estimate sidewalk width in the immediate foreground55.

This MVP architecture successfully synthesizes GIS topology, REST API payloads, and targeted foundation model inference, proving the feasibility of the Bangkok Sidewalk Accessibility Intelligence concept without succumbing to paralyzing annotation burdens.

#### **Works cited**

> 1. Bangkok's Pedestrian Revolution: New Sidewalk Standards, [https://www.nationthailand.com/thailand/bangkok/40047694](https://www.nationthailand.com/thailand/bangkok/40047694)  
> 2. Bangkok enhances pedestrian safety and accessibility through new, [https://www.pattayamail.com/thailandnews/bangkok-enhances-pedestrian-safety-and-accessibility-through-new-footpath-standards-459217](https://www.pattayamail.com/thailandnews/bangkok-enhances-pedestrian-safety-and-accessibility-through-new-footpath-standards-459217)  
> 3. ตามกฎกระทรวงกําหนดสิ่งอำนวยความสะดวกในอาคารสำหรับผู้พิการหรือ, [https://www.nonkoon.go.th/fileupload/7959658782.pdf](https://www.nonkoon.go.th/fileupload/7959658782.pdf)  
> 4. A Guide to Accessibility Law in Thailand, [https://www.cibeslift.co.th/en/blog/a-guide-to-accessibility-law-in-thailand-how-buildings-must-adapt-for-inclusivity/](https://www.cibeslift.co.th/en/blog/a-guide-to-accessibility-law-in-thailand-how-buildings-must-adapt-for-inclusivity/)  
> 5. การสารวจและการจัดทาสิ่งอานวยความสะดวกขั้นพ \- สำนัก วิชา วิศวกรรมศาสตร์, [http://eng.sut.ac.th/ce/ce\_course/download/project/1-54/13PANUWAT%20PLANGKLANG.pdf](http://eng.sut.ac.th/ce/ce_course/download/project/1-54/13PANUWAT%20PLANGKLANG.pdf)  
> 6. BMA vows to improve sidewalks to be more accessible to, [https://www.nationthailand.com/thailand/general/40037061](https://www.nationthailand.com/thailand/general/40037061)  
> 7. ทางเท้า เป็นจุดเริ่มต้นการเดินทางในแต่ละวันของคนเมืองใน กทม., [https://greener.bangkok.go.th/pavement-bangkok/](https://greener.bangkok.go.th/pavement-bangkok/)  
> 8. Sidewalks are the starting point of daily travel for city people in, [https://greener.bangkok.go.th/en/pavement-bangkok/](https://greener.bangkok.go.th/en/pavement-bangkok/)  
> 9. API Documentation \- Mapillary, [https://www.mapillary.com/developer/api-documentation](https://www.mapillary.com/developer/api-documentation)  
> 10. Getting Started with the new Mapillary API v4, [https://blog.mapillary.com/update/2021/06/23/getting-started-with-the-new-mapillary-api-v4.html](https://blog.mapillary.com/update/2021/06/23/getting-started-with-the-new-mapillary-api-v4.html)  
> 11. Map features \- Mapillary, [https://help.mapillary.com/hc/en-us/articles/115002332165-Map-features](https://help.mapillary.com/hc/en-us/articles/115002332165-Map-features)  
> 12. mapillary/api-demo \- GitHub, [https://github.com/mapillary/api-demo/](https://github.com/mapillary/api-demo/)  
> 13. Mapillary Vistas \- Dataset Ninja, [https://datasetninja.com/mapillary-vistas-dataset](https://datasetninja.com/mapillary-vistas-dataset)  
> 14. Cityscapes Dataset \- Semantic Segmentation \- Ultralytics YOLO, [https://docs.ultralytics.com/datasets/semantic/cityscapes](https://docs.ultralytics.com/datasets/semantic/cityscapes)  
> 15. Dataset list \- A list of the biggest machine learning datasets, [https://www.datasetlist.com/](https://www.datasetlist.com/)  
> 16. Cityscapes Dataset – Semantic Understanding of Urban Street Scenes, [https://www.cityscapes-dataset.com/](https://www.cityscapes-dataset.com/)  
> 17. Terms and Conditions \- Cityscapes Dataset, [https://www.cityscapes-dataset.com/license/](https://www.cityscapes-dataset.com/license/)  
> 18. Overpass API \- Geofabrik, [https://www.geofabrik.de/data/overpass-api.html](https://www.geofabrik.de/data/overpass-api.html)  
> 19. Key:crossing \- OpenStreetMap Wiki, [https://wiki.openstreetmap.org/wiki/Key:crossing](https://wiki.openstreetmap.org/wiki/Key:crossing)  
> 20. Traffy x Bangkok \- Traffy Fondue, [https://share.traffy.in.th/](https://share.traffy.in.th/)  
> 21. Traffy x Bangkok \- Traffy Fondue, [https://bangkok.traffy.in.th/](https://bangkok.traffy.in.th/)  
> 22. Traffy Fondue Resolves 79% of Complaints in Two Years, [https://thainews.prd.go.th/nbtworld/news/view/384905/?bid=1](https://thainews.prd.go.th/nbtworld/news/view/384905/?bid=1)  
> 23. ระบบการให้บริการข้อมูลภูมิสารสนเทศกลาง (Bma Gis Portal), [https://webportal.bangkok.go.th/bmahelpdesk/page/sub/22684/%E0%B8%A3%E0%B8%B0%E0%B8%9A%E0%B8%9A%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B9%83%E0%B8%AB%E0%B9%89%E0%B8%9A%E0%B8%A3%E0%B8%B4%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5%E0%B8%A0%E0%B8%B9%E0%B8%A1%E0%B8%B4%E0%B8%AA%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%99%E0%B9%80%E0%B8%97%E0%B8%A8%E0%B8%81%E0%B8%A5%E0%B8%B2%E0%B8%87-Bma-Gis-Portal](https://webportal.bangkok.go.th/bmahelpdesk/page/sub/22684/%E0%B8%A3%E0%B8%B0%E0%B8%9A%E0%B8%9A%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B9%83%E0%B8%AB%E0%B9%89%E0%B8%9A%E0%B8%A3%E0%B8%B4%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5%E0%B8%A0%E0%B8%B9%E0%B8%A1%E0%B8%B4%E0%B8%AA%E0%B8%B2%E0%B8%A3%E0%B8%AA%E0%B8%99%E0%B9%80%E0%B8%97%E0%B8%A8%E0%B8%81%E0%B8%A5%E0%B8%B2%E0%B8%87-Bma-Gis-Portal)  
> 24. ข้อมูลเมืองเพื่อประโยชน์ในการวิเคราะห์พัฒนา \- หน่วยงานกรุงเทพมหานคร, [https://webportal.bangkok.go.th/training/page/sub/31919/%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5%E0%B9%80%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%87%E0%B9%80%E0%B8%9E%E0%B8%B7%E0%B9%88%E0%B8%AD%E0%B8%9B%E0%B8%A3%E0%B8%B0%E0%B9%82%E0%B8%A2%E0%B8%8A%E0%B8%99%E0%B9%8C%E0%B9%83%E0%B8%99%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%A7%E0%B8%B4%E0%B9%80%E0%B8%84%E0%B8%A3%E0%B8%B2%E0%B8%B0%E0%B8%AB%E0%B9%8C%E0%B8%9E%E0%B8%B1%E0%B8%92%E0%B8%99%E0%B8%B2](https://webportal.bangkok.go.th/training/page/sub/31919/%E0%B8%82%E0%B9%89%E0%B8%AD%E0%B8%A1%E0%B8%B9%E0%B8%A5%E0%B9%80%E0%B8%A1%E0%B8%B7%E0%B8%AD%E0%B8%87%E0%B9%80%E0%B8%9E%E0%B8%B7%E0%B9%88%E0%B8%AD%E0%B8%9B%E0%B8%A3%E0%B8%B0%E0%B9%82%E0%B8%A2%E0%B8%8A%E0%B8%99%E0%B9%8C%E0%B9%83%E0%B8%99%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%A7%E0%B8%B4%E0%B9%80%E0%B8%84%E0%B8%A3%E0%B8%B2%E0%B8%B0%E0%B8%AB%E0%B9%8C%E0%B8%9E%E0%B8%B1%E0%B8%92%E0%B8%99%E0%B8%B2)  
> 25. From the Financial Bazooka to the City Planning Bazooka: Proposal, [https://theurbanis.com/economy/16/09/2020/3620](https://theurbanis.com/economy/16/09/2020/3620)  
> 26. BUILDING THAILAND'S FUTURE TODAY \- World Bank Documents, [https://documents1.worldbank.org/curated/en/099090126231031160/pdf/P509945-66f89b76-d5fe-4ab6-a7a9-2ce3f3bb74f5.pdf](https://documents1.worldbank.org/curated/en/099090126231031160/pdf/P509945-66f89b76-d5fe-4ab6-a7a9-2ce3f3bb74f5.pdf)  
> 27. HUGE collection of geo data sets from Data.go.th \- ประเทศไทย, [https://community.openstreetmap.org/t/huge-collection-of-geo-data-sets-from-data-go-th/76013](https://community.openstreetmap.org/t/huge-collection-of-geo-data-sets-from-data-go-th/76013)  
> 28. Open Data API Quick Guide \- สำนักงานพัฒนารัฐบาลดิจิทัล (องค์การ, [https://www.dga.or.th/document-sharing/infographic/60672/](https://www.dga.or.th/document-sharing/infographic/60672/)  
> 29. เว็บไซต์ data.go.th เปิด API ให้ดึง Dataset ได้สะดวกเลยนะ \- DGA, [https://www.dga.or.th/document-sharing/dga-channel/52102/](https://www.dga.or.th/document-sharing/dga-channel/52102/)  
> 30. gistda data cube, [https://datacube.gistda.or.th/](https://datacube.gistda.or.th/)  
> 31. Copernicus DEM \- Global and European Digital Elevation Model, [https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)  
> 32. STAC Datasets, [https://stacspec.org/en/about/datasets/](https://stacspec.org/en/about/datasets/)  
> 33. Overpass API/Overpass API by Example \- OpenStreetMap Wiki, [https://wiki.openstreetmap.org/wiki/Overpass\_API/Overpass\_API\_by\_Example](https://wiki.openstreetmap.org/wiki/Overpass_API/Overpass_API_by_Example)  
> 34. The Mapillary Vistas Dataset for Semantic Understanding of Street, [https://www.researchgate.net/publication/322060220\_The\_Mapillary\_Vistas\_Dataset\_for\_Semantic\_Understanding\_of\_Street\_Scenes](https://www.researchgate.net/publication/322060220_The_Mapillary_Vistas_Dataset_for_Semantic_Understanding_of_Street_Scenes)  
> 35. stevenbucaille/image-segmentation-models-dataset \- Hugging Face, [https://huggingface.co/datasets/stevenbucaille/image-segmentation-models-dataset/viewer](https://huggingface.co/datasets/stevenbucaille/image-segmentation-models-dataset/viewer)  
> 36. การทำงาน ETL กับข้อมูล Traffy Fondue บนเว็บผ่าน ArcGIS Online ด้วย, [https://medium.com/gisard/data-pipelines-etl-traffy-fondue-eb92f0feb670](https://medium.com/gisard/data-pipelines-etl-traffy-fondue-eb92f0feb670)  
> 37. A Case Study of the Traffy Fondue in Bangkokhttps://www.researchgate.net/publication/398892961\_bImpact\_of\_Information\_Technology\_on\_Urban\_Management\_Efficiency\_A\_Case\_Study\_of\_the\_Traffy\_Fondue\_in\_Bangkokb  
> 38. JSON Schema Explained: Validate Your API Data Before It Breaks, [https://dev.to/snappy\_tools/json-schema-explained-validate-your-api-data-before-it-breaks-production-10n4](https://dev.to/snappy_tools/json-schema-explained-validate-your-api-data-before-it-breaks-production-10n4)  
> 39. กองนโยบายและแผนงาน สำนักการวางผังและพัฒนาเมือง กรุงเทพมหานคร, [https://webportal.bangkok.go.th/public/user\_files\_editor/354/%E0%B8%B7study/2.%20%E0%B8%A3%E0%B8%B2%E0%B8%A2%E0%B8%87%E0%B8%B2%E0%B8%99%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%A8%E0%B8%B6%E0%B8%81%E0%B8%A9%E0%B8%B2%20%20%E0%B8%9B%E0%B8%B1%E0%B8%8D%E0%B8%AB%E0%B8%B2%E0%B8%97%E0%B8%B5%E0%B9%88%E0%B8%A3%E0%B8%B1%E0%B8%9A%E0%B9%81%E0%B8%88%E0%B9%89%E0%B8%87%E0%B9%83%E0%B8%99%E0%B8%A3%E0%B8%B0%E0%B8%9A%E0%B8%9A%20Traffy%20F.pdf](https://webportal.bangkok.go.th/public/user_files_editor/354/%E0%B8%B7study/2.%20%E0%B8%A3%E0%B8%B2%E0%B8%A2%E0%B8%87%E0%B8%B2%E0%B8%99%E0%B8%81%E0%B8%B2%E0%B8%A3%E0%B8%A8%E0%B8%B6%E0%B8%81%E0%B8%A9%E0%B8%B2%20%20%E0%B8%9B%E0%B8%B1%E0%B8%8D%E0%B8%AB%E0%B8%B2%E0%B8%97%E0%B8%B5%E0%B9%88%E0%B8%A3%E0%B8%B1%E0%B8%9A%E0%B9%81%E0%B8%88%E0%B9%89%E0%B8%87%E0%B9%83%E0%B8%99%E0%B8%A3%E0%B8%B0%E0%B8%9A%E0%B8%9A%20Traffy%20F.pdf)  
> 40. The Mapillary Vistas Dataset for Semantic Understanding of Street, [https://openaccess.thecvf.com/content\_ICCV\_2017/papers/Neuhold\_The\_Mapillary\_Vistas\_ICCV\_2017\_paper.pdf](https://openaccess.thecvf.com/content_ICCV_2017/papers/Neuhold_The_Mapillary_Vistas_ICCV_2017_paper.pdf)  
> 41. Street-level imagery dataset for the detection of informal vendors in, [https://pmc.ncbi.nlm.nih.gov/articles/PMC12337018/](https://pmc.ncbi.nlm.nih.gov/articles/PMC12337018/)  
> 42. Informal Economy: Case Study of Street Vendors in Bangkok, [https://ideas.repec.org/a/apa/ijbaas/2016p29-36.html](https://ideas.repec.org/a/apa/ijbaas/2016p29-36.html)  
> 43. ข้อมูลเปิดกรุงเทพมหานคร \- กองสารสนเทศภูมิศาสตร์ สยป., [https://webportal.bangkok.go.th/gis/page/sub/9558/-/0/info/395423](https://webportal.bangkok.go.th/gis/page/sub/9558/-/0/info/395423)  
> 44. Open Data \- สำนักงานเขตดอนเมือง \- หน่วยงานกรุงเทพมหานคร, [https://webportal.bangkok.go.th/donmueang/page/main/5509/Open-Data](https://webportal.bangkok.go.th/donmueang/page/main/5509/Open-Data)  
> 45. a case study of banthat thong road, bangkok, thailand, [http://ethesisarchive.library.tu.ac.th/thesis/2022/TU\_2022\_6316123055\_15866\_27421.pdf](http://ethesisarchive.library.tu.ac.th/thesis/2022/TU_2022_6316123055_15866_27421.pdf)  
> 46. The Walking Bangkapi: Inclusive pedestrian network's integrated, [https://soad.kmutt.ac.th/wp-content/uploads/2024/03/INTJ01.pdf](https://soad.kmutt.ac.th/wp-content/uploads/2024/03/INTJ01.pdf)  
> 47. Mapillary API: FAQs & Examples, [https://www.mapillary.com/developer/api-documentation/faq](https://www.mapillary.com/developer/api-documentation/faq)  
> 48. API V4 \- Vector tiles on the web \- Website \- Mapillary Forum, [https://forum.mapillary.com/t/api-v4-vector-tiles-on-the-web/5226](https://forum.mapillary.com/t/api-v4-vector-tiles-on-the-web/5226)  
> 49. Wheelchair-Accessible Urban Rail Exits Analysis | PDF \- Scribd, [https://www.scribd.com/document/963132636/Investigating-the-Availability-of-Wheelchair-Accessible-Exits-of-Urban-Rail](https://www.scribd.com/document/963132636/Investigating-the-Availability-of-Wheelchair-Accessible-Exits-of-Urban-Rail)  
> 50. Get started \- ZenSVI Documentation, [https://zensvi.readthedocs.io/en/stable/example.html](https://zensvi.readthedocs.io/en/stable/example.html)  
> 51. A Two-Stage Pipeline for Bootstrapping Curb Ramp Detection in, [https://arxiv.org/html/2508.09415v1](https://arxiv.org/html/2508.09415v1)  
> 52. Digital Elevation Models Compared: SRTM, ALOS, Copernicus DEM, [https://offnadir-delta.com/blog/digital-elevation-models-dem-comparison](https://offnadir-delta.com/blog/digital-elevation-models-dem-comparison)  
> 53. Product Handbook \- Copernicus DEM, [https://dataspace.copernicus.eu/sites/default/files/media/files/2024-06/geo1988-copernicusdem-spe-002\_producthandbook\_i5.0.pdf](https://dataspace.copernicus.eu/sites/default/files/media/files/2024-06/geo1988-copernicusdem-spe-002_producthandbook_i5.0.pdf)  
> 54. Monocular Depth Estimation from a Single Image \- OpenReview, [https://openreview.net/pdf/72245e368e07bb09704d4b61f32a003834e1b6b1.pdf](https://openreview.net/pdf/72245e368e07bb09704d4b61f32a003834e1b6b1.pdf)  
> 55. Measuring What You Never Notice (I): A Computer Vision Approach, [https://medium.com/@maciej.adamiak/measuring-what-you-never-notice-a-computer-vision-approach-to-accessible-paths-1b651c0d39b9](https://medium.com/@maciej.adamiak/measuring-what-you-never-notice-a-computer-vision-approach-to-accessible-paths-1b651c0d39b9)  
> 56. A Computer Vision Approach to Accessible Paths – HeiGIT, [https://heigit.org/measuring-what-you-never-notice-a-computer-vision-approach-to-accessible-paths/](https://heigit.org/measuring-what-you-never-notice-a-computer-vision-approach-to-accessible-paths/)  
> 57. GenDepth: Generalizing Monocular Depth Estimation for Arbitrary, [https://arxiv.org/html/2312.06021v1](https://arxiv.org/html/2312.06021v1)  
> 58. DAPM: UAV Monocular Depth Estimation from Any Height, Pitch, [https://arxiv.org/html/2607.21438v1](https://arxiv.org/html/2607.21438v1)  
> 59. Overpass API & Road Lanes \- python \- Stack Overflow, [https://stackoverflow.com/questions/78792196/overpass-api-road-lanes](https://stackoverflow.com/questions/78792196/overpass-api-road-lanes)  
> 60. Loading Data from OpenStreetMap with Python and the Overpass API, [https://medium.com/data-science/loading-data-from-openstreetmap-with-python-and-the-overpass-api-513882a27fd0](https://medium.com/data-science/loading-data-from-openstreetmap-with-python-and-the-overpass-api-513882a27fd0)