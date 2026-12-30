(() => {
  "use strict";

  const DEFAULT_CENTER = [13.742, 100.520];
  const DEFAULT_ZOOM = 12;
  const prefersReducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isCoarsePointer = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;

  const DISTRICT_HUBS_INDEX = {
    "Phasi Charoen": {
      keywords: ["bang wa", "บางหว้า", "bts bang wa", "mrt bang wa", "phetkasem", "เพชรเกษม", "bang phai", "บางไผ่", "seacon bangkae", "siam university", "khlong bang luang"],
      label: "Bang Wa (บางหว้า) · Phetkasem Corridor",
      focusLatLon: [13.7208, 100.4578]
    },
    "Pathum Wan": {
      keywords: ["lumphini", "ลุมพินี", "hua lamphong", "หัวลำโพง", "siam", "สยาม", "chidlom", "ชิดลม", "phloen chit", "เพลินจิต", "sam yan", "สามย่าน", "ratchadamri", "ราชดำริ", "mbk", "chulalongkorn", "witthayu", "wireless road"],
      label: "Lumphini · Siam · Sam Yan · Chidlom",
      focusLatLon: [13.7330, 100.5340]
    },
    "Pom Prap Sattru Phai": {
      keywords: ["hua lamphong", "หัวลำโพง", "klong thom", "คลองถม", "golden mount", "ภูเขาทอง", "wat saket", "bobae", "โบ๊เบ๊", "charoen krung"],
      label: "Hua Lamphong Border · Golden Mount",
      focusLatLon: [13.7440, 100.5130]
    },
    "Bang Rak": {
      keywords: ["silom", "สีลม", "sala daeng", "ศาลาแดง", "sam yan", "si phraya", "สี่พระยา", "surawong", "สุรวงศ์", "bang rak", "บางรัก", "chong nonsi", "saphan taksin", "charoen krung"],
      label: "Silom · Sala Daeng · Si Phraya",
      focusLatLon: [13.7265, 100.5260]
    },
    "Sathon": {
      keywords: ["sathorn", "sathon", "สาทร", "chong nonsi", "ช่องนนทรี", "saint louis", "เซนต์หลุยส์", "suan phlu", "สวนพลู", "thung maha mek"],
      label: "Sathorn · Chong Nonsi · Suan Phlu",
      focusLatLon: [13.7190, 100.5340]
    },
    "Thon Buri": {
      keywords: ["wongwian yai", "วงเวียนใหญ่", "talat phlu", "ตลาดพลู", "pho nimit", "โพธิ์นิมิตร", "bukkhalo", "ดาวคะนอง", "dao khanong"],
      label: "Wongwian Yai · Talat Phlu · Pho Nimit",
      focusLatLon: [13.7222, 100.4932]
    },
    "Bangkok Yai": {
      keywords: ["tha phra", "ท่าพระ", "wat arun", "วัดอรุณ", "itsaraphap", "อิสรภาพ", "charan sanitwong", "จรัญสนิทวงศ์"],
      label: "Tha Phra · Wat Arun · Itsaraphap",
      focusLatLon: [13.7295, 100.4742]
    },
    "Khlong San": {
      keywords: ["iconsiam", "ไอคอนสยาม", "krung thon buri", "กรุงธนบุรี", "charoen nakhon", "เจริญนคร", "khlong san", "คลองสาน"],
      label: "Krung Thon Buri · Charoen Nakhon · ICONSIAM",
      focusLatLon: [13.7260, 100.5060]
    },
    "Phra Nakhon": {
      keywords: ["grand palace", "สนามหลวง", "sanam luang", "khao san", "ข้าวสาร", "pak khlong talat", "ปากคลองตลาด", "sam yot", "สามยอด", "ratchadamnoen"],
      label: "Sanam Luang · Khao San · Sam Yot",
      focusLatLon: [13.7563, 100.4980]
    },
    "Samphanthawong": {
      keywords: ["yaowarat", "เยาวราช", "yaowaphanit", "เยาวพานิชย์", "song wat", "ทรงวาด", "chinatown", "wat mangkon", "วัดมังกร", "sampheng", "สำเพ็ง", "talat noi", "ตลาดน้อย"],
      label: "Yaowarat (Chinatown) · Yaowaphanit · Song Wat",
      focusLatLon: [13.7388, 100.5082]
    },
    "Khlong Toei": {
      keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "nana", "นานา", "phrom phong", "พร้อมพงษ์", "queen sirikit", "คลองเตย", "rama iv", "พระราม 4", "ekkamai", "เอกมัย"],
      label: "Asok · Phrom Phong · Queen Sirikit · Rama IV",
      focusLatLon: [13.7230, 100.5600]
    },
    "Watthana": {
      keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "thong lo", "ทองหล่อ", "ekkamai", "เอกมัย", "phrom phong", "พร้อมพงษ์", "nana", "นานา", "on nut"],
      label: "Sukhumvit · Thong Lo · Ekkamai · Asok",
      focusLatLon: [13.7360, 100.5750]
    },
    "Ratchathewi": {
      keywords: ["victory monument", "อนุสาวรีย์ชัย", "pratunam", "ประตูน้ำ", "phaya thai", "พญาไท", "ratchathewi", "ราชเทวี", "makkasan", "มักกะสัน"],
      label: "Victory Monument · Phaya Thai · Pratunam",
      focusLatLon: [13.7580, 100.5345]
    },
    "Phaya Thai": {
      keywords: ["ari", "อารีย์", "sanam pao", "สนามเป้า", "saphan khwai", "สะพานควาย", "phahonyothin", "พหลโยธิน"],
      label: "Ari · Sanam Pao · Saphan Khwai",
      focusLatLon: [13.7795, 100.5446]
    },
    "Chatuchak": {
      keywords: ["mo chit", "หมอชิต", "chatuchak", "จตุจักร", "lat phrao", "ลาดพร้าว", "kasetsart", "เกษตรศาสตร์", "ratchayothin"],
      label: "Mo Chit · Chatuchak Park · Ha Yaek Lat Phrao",
      focusLatLon: [13.8025, 100.5538]
    },
    "Bang Sue": {
      keywords: ["krung thep aphiwat", "กรุงเทพอภิวัฒน์", "bang sue", "บางซื่อ", "tao poon", "เตาปูน", "bang son", "บางซ่อน"],
      label: "Krung Thep Aphiwat · Tao Poon · Bang Sue",
      focusLatLon: [13.8060, 100.5310]
    },
    "Huai Khwang": {
      keywords: ["rama 9", "พระราม 9", "ratchada", "รัชดา", "huai khwang", "ห้วยขวาง", "sutthisan", "สุทธิสาร"],
      label: "Rama IX · Ratchadaphisek · Huai Khwang",
      focusLatLon: [13.7740, 100.5740]
    },
    "Din Daeng": {
      keywords: ["din daeng", "ดินแดง", "ratchada", "รัชดา", "cultural centre", "ศูนย์วัฒนธรรม", "vibhavadi"],
      label: "Thailand Cultural Centre · Ratchada",
      focusLatLon: [13.7650, 100.5620]
    },
    "Bang Khae": {
      keywords: ["bang khae", "บางแค", "lak song", "หลักสอง", "the mall bangkhae", "phetkasem", "เพชรเกษม"],
      label: "Bang Khae · MRT Lak Song · Phetkasem West",
      focusLatLon: [13.7130, 100.4080]
    },
    "Chom Thong": {
      keywords: ["wutthakat", "วุฒากาศ", "chom thong", "จอมทอง", "rama 2", "พระราม 2", "bang mod", "บางมด"],
      label: "BTS Wutthakat · Bang Mod · Rama II",
      focusLatLon: [13.6940, 100.4640]
    },
    "Bang Na": {
      keywords: ["bang na", "บางนา", "bearing", "แบริ่ง", "udom suk", "อุดมสุข", "bitec", "ไบเทค"],
      label: "Bang Na · Udom Suk · BITEC · Bearing",
      focusLatLon: [13.6680, 100.6048]
    },
    "Phra Khanong": {
      keywords: ["on nut", "อ่อนนุช", "bang chak", "บางจาก", "punnawithi", "ปุณณวิถี"],
      label: "On Nut · Bang Chak · Punnawithi",
      focusLatLon: [13.6990, 100.6010]
    },
    "Bang Phlat": {
      keywords: ["pin klao", "ปิ่นเกล้า", "bang yi khan", "บางยี่ขัน", "sirindhorn", "สิรินธร", "bang phlat", "บางพลัด"],
      label: "Pin Klao · Sirindhorn · Bang Yi Khan",
      focusLatLon: [13.7780, 100.4860]
    },
    "Bangkok Noi": {
      keywords: ["siriraj", "ศิริราช", "fai chai", "ไฟฉาย", "bang khun non", "บางขุนนนท์", "wang lang", "วังหลัง"],
      label: "Siriraj Hospital · Bang Khun Non · Fai Chai",
      focusLatLon: [13.7580, 100.4720]
    },
    "Don Mueang": {
      keywords: ["don mueang", "ดอนเมือง", "airport", "สนามบินดอนเมือง", "song prapha", "สรงประภา"],
      label: "Don Mueang Airport · SRT Red Line",
      focusLatLon: [13.9180, 100.5950]
    },
    "Lat Krabang": {
      keywords: ["lat krabang", "ลาดกระบัง", "suvarnabhumi", "สุวรรณภูมิ", "airport rail link", "kmitl"],
      label: "Lat Krabang · Airport Rail Link · KMITL",
      focusLatLon: [13.7280, 100.7480]
    },
    "Thawi Watthana": {
      keywords: ["thawi watthana", "ทวีวัฒนา", "utthayan", "อุทยาน", "phutthamonthon", "salaya"],
      label: "Utthayan (Aksa) · Phutthamonthon Sai 2–4",
      focusLatLon: [13.7765, 100.3620]
    }
  };

  const TRIP_STORY_META = {
    OD_03: {
      short: "Chidlom Skywalk",
      title: "Chidlom Skywalk Crossing",
      context: "Ground-level detour around a single skywalk staircase."
    },
    OD_05: {
      short: "Rama IV Overpass",
      title: "Rama IV Footbridge Overpass",
      context: "Overpass stairs leave no mapped step-free crossing nearby."
    },
    OD_04: {
      short: "Ratchadamri Gate",
      title: "Ratchadamri / Lumphini West",
      context: "Sidewalk detour bypassing curbside steps near the park entrance."
    },
    OD_06: {
      short: "Bang Wa → Wongwian Yai",
      title: "Bang Wa → Wongwian Yai",
      context: "West Bangkok corridor detouring around pedestrian overpasses."
    },
    OD_07: {
      short: "Hua Lamphong → Lumphini",
      title: "Hua Lamphong → Lumphini Park",
      context: "Rama IV corridor route comparing all three modes."
    },
    OD_01: {
      short: "Lumphini SW → NE",
      title: "Lumphini Park (Sala Daeng → Sarasin Gate)",
      context: "Continuous step-free park pathway shared by walkers, wheelchairs, and cyclists."
    },
    OD_02: {
      short: "Lumphini W → SE",
      title: "Lumphini Park (Ratchadamri → Rama IV Gate)",
      context: "Direct diagonal park path with zero mapped stair barriers."
    }
  };

  const TRIP_ORDER = ["OD_03", "OD_05", "OD_04", "OD_06", "OD_07", "OD_01", "OD_02"];

  const SOURCE_PROVENANCE = {
    osm_explicit: { badge: "ev-measured", tag: "Measured", label: "Explicit OSM wheelchair tag" },
    regulatory_width_and_surface: { badge: "ev-measured", tag: "Measured", label: "OSM width ≥1.5 m & smooth" },
    ground_truth_audit: { badge: "ev-measured", tag: "Measured", label: "Street View field audit" },
    cv_detection: { badge: "ev-measured", tag: "Measured", label: "Guarded street-photo CV" },
    osm_inferred_pedestrian_street: { badge: "ev-inferred", tag: "Inferred", label: "Smooth pedestrian / living street" },
    node_curb_propagation: { badge: "ev-inferred", tag: "Inferred", label: "Nearby curb ramp (≤300 m guard)" }
  };

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function safeHttpsUrl(rawUrl) {
    if (!rawUrl) return "";
    try {
      const parsed = new URL(String(rawUrl));
      return parsed.protocol === "https:" ? parsed.href : "";
    } catch (_) {
      return "";
    }
  }

  function numOrNull(v) {
    if (v === null || v === undefined || v === "") return null;
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }

  function fmtNum(v, decimals = 0) {
    const n = numOrNull(v);
    if (n === null) return "—";
    return n.toLocaleString("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals
    });
  }

  function fmtPct(v, decimals = 1) {
    const n = numOrNull(v);
    if (n === null) return "—";
    return `${n.toFixed(decimals)}%`;
  }

  function fmtInt(v) {
    const n = numOrNull(v);
    if (n === null) return "—";
    return Math.round(n).toLocaleString("en-US");
  }

  function formatMeters(meters) {
    const m = numOrNull(meters);
    if (m === null) return "—";
    if (m < 1000) return `${Math.round(m)} m`;
    if (m < 10000) return `${(m / 1000).toFixed(1)} km`;
    return `${Math.round(m / 1000).toLocaleString("en-US")} km`;
  }

  function formatKm(kmVal) {
    const km = numOrNull(kmVal);
    if (km === null) return "—";
    if (km === 0) return "0 km";
    if (km < 1) return `${Math.round(km * 1000)} m`;
    if (km < 100) return `${km.toFixed(1)} km`;
    return `${km.toLocaleString("en-US", { maximumFractionDigits: 1 })} km`;
  }

  function formatDuration(mins) {
    const m = numOrNull(mins);
    if (m === null || m <= 0) return "";
    if (m < 1) return "<1 min";
    if (m < 60) return `${Math.round(m)} min`;
    const h = Math.floor(m / 60);
    const rem = Math.round(m % 60);
    return rem > 0 ? `${h}h ${rem}m` : `${h}h`;
  }

  function evBadgeHtml(tag, cls) {
    return `<span class="ev-badge ${esc(cls)}">${esc(tag)}</span>`;
  }

  function scrollToElement(el, block = "start") {
    if (!el) return;
    el.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block });
  }

  const SAFE_EVAL = (typeof EVAL_SUMMARY === "object" && EVAL_SUMMARY) ? EVAL_SUMMARY : {};
  const SAFE_AUDIT = (typeof ERROR_AUDIT === "object" && ERROR_AUDIT) ? ERROR_AUDIT : {};
  const SAFE_VALIDATION = (typeof VALIDATION_METRICS === "object" && VALIDATION_METRICS) ? VALIDATION_METRICS : null;
  const SAFE_CV_METRICS = (typeof CV_METRICS === "object" && CV_METRICS) ? CV_METRICS : null;
  const SAFE_TRAFFY_SUMMARY = (typeof TRAFFY_SUMMARY === "object" && TRAFFY_SUMMARY) ? TRAFFY_SUMMARY : null;
  const SAFE_OBSTACLES_META = (typeof OBSTACLES_META === "object" && OBSTACLES_META) ? OBSTACLES_META : null;
  const SAFE_NARROW_GEOJSON = (typeof NARROW_BARRIERS_GEOJSON === "object" && NARROW_BARRIERS_GEOJSON)
    ? NARROW_BARRIERS_GEOJSON
    : { type: "FeatureCollection", features: [] };

  const RAW_MISS = SAFE_AUDIT.raw_osm_missingness_pct || SAFE_AUDIT.attribute_missingness_pct || {};
  const POST_COV = SAFE_AUDIT.post_fusion_coverage || {};
  const CV_RECON = SAFE_AUDIT.cv_statistics_reconciliation || {};
  const CLASS_50 = SAFE_EVAL.path_classification_breakdown?.district_50 || null;
  const CLASS_BBOX = SAFE_EVAL.path_classification_breakdown?.bbox_layer || null;
  const STAIR_INFO = SAFE_EVAL.path_classification_breakdown?.stairs || null;
  const WIDTH_COMP = SAFE_EVAL.width_compliance_summary || null;

  function getDisplayScore(rawScore) {
    const n = numOrNull(rawScore);
    return n === null ? null : Math.round(n);
  }

  function getTier(displayScore) {
    const s = numOrNull(displayScore);
    if (s === null) {
      return { key: "major", label: "Unknown", short: "Unknown", range: "N/A", fill: "#94a3b8", stroke: "#475569", pillClass: "detail-sparse" };
    }
    if (s >= 60) {
      return { key: "better", label: "Higher relative access", short: "Higher", range: "60+", fill: "#0369a1", stroke: "#0c4a6e", pillClass: "tier-better" };
    }
    if (s >= 50) {
      return { key: "moderate", label: "Moderate", short: "Moderate", range: "50–59", fill: "#7dd3fc", stroke: "#0284c7", pillClass: "tier-moderate" };
    }
    if (s >= 45) {
      return { key: "limited", label: "Limited", short: "Limited", range: "45–49", fill: "#fbbf24", stroke: "#b45309", pillClass: "tier-limited" };
    }
    return { key: "major", label: "Major gaps", short: "Major gaps", range: "<45", fill: "#be123c", stroke: "#881337", pillClass: "tier-major" };
  }

  function getCoverageBadge(confidenceRaw) {
    const pct = getDisplayScore(confidenceRaw);
    if (pct === null) return { label: "Coverage unknown", short: "Unknown", cls: "detail-sparse", pct: null };
    if (pct >= 70) return { label: `High map data coverage (${pct}%)`, short: `Coverage ${pct}%`, cls: "detail-high", pct };
    if (pct >= 45) return { label: `Moderate map data coverage (${pct}%)`, short: `Coverage ${pct}%`, cls: "detail-moderate", pct };
    return { label: `Sparse map data (${pct}%)`, short: `Sparse ${pct}%`, cls: "detail-sparse", pct };
  }

  function getBikeTier(score) {
    const s = numOrNull(score);
    if (s === null) return getTier(null);
    if (s >= 60) return { key: "better", short: "Strong", fill: "#c2410c", stroke: "#7c2d12", pillClass: "tier-better" };
    if (s >= 40) return { key: "moderate", short: "Moderate", fill: "#fb923c", stroke: "#c2410c", pillClass: "tier-moderate" };
    if (s >= 20) return { key: "limited", short: "Limited", fill: "#fed7aa", stroke: "#ea580c", pillClass: "tier-limited" };
    return { key: "major", short: "Sparse", fill: "#f1f5f9", stroke: "#94a3b8", pillClass: "detail-sparse" };
  }

  function getCoverageTier(score) {
    const s = numOrNull(score);
    if (s === null) return getTier(null);
    if (s >= 70) return { key: "better", short: "High", fill: "#0f766e", stroke: "#115e59", pillClass: "detail-high" };
    if (s >= 45) return { key: "moderate", short: "Moderate", fill: "#5eead4", stroke: "#0f766e", pillClass: "detail-moderate" };
    return { key: "major", short: "Sparse", fill: "#cbd5e1", stroke: "#64748b", pillClass: "detail-sparse" };
  }

  let activeLens = "wheelchair"; // "wheelchair" | "bicycle" | "coverage"

  function getActiveMetricForFeature(p) {
    if (activeLens === "bicycle") {
      const s = getDisplayScore(p.bicycle_mobility_score);
      return { score: s, rank: p.bicycle_mobility_rank, tier: getBikeTier(s), unit: "/100", label: "Cycling" };
    }
    if (activeLens === "coverage") {
      const s = getDisplayScore(p.data_confidence_score);
      return { score: s, rank: p._covRank, tier: getCoverageTier(s), unit: "%", label: "Coverage" };
    }
    const s = getDisplayScore(p.wheelchair_accessibility_score ?? p.accessibility_score);
    return { score: s, rank: p.accessibility_rank, tier: getTier(s), unit: "/100", label: "WC Score" };
  }

  // Normalize & precompute district metadata
  const districtFeatures = (DISTRICTS_GEOJSON.features || []).map((feat) => {
    const p = feat.properties || {};
    p._displayScore = getDisplayScore(p.wheelchair_accessibility_score ?? p.accessibility_score);
    p._bikeDisplayScore = getDisplayScore(p.bicycle_mobility_score);
    p._tier = getTier(p._displayScore);
    p._coverage = getCoverageBadge(p.data_confidence_score);
    return feat;
  });

  // Compute deterministic coverage ranks
  [...districtFeatures]
    .sort((a, b) => (numOrNull(b.properties.data_confidence_score) ?? -1) - (numOrNull(a.properties.data_confidence_score) ?? -1))
    .forEach((f, idx) => { f.properties._covRank = idx + 1; });

  function getSortedByActiveLens() {
    return [...districtFeatures].sort((a, b) => {
      const ma = getActiveMetricForFeature(a.properties);
      const mb = getActiveMetricForFeature(b.properties);
      return (numOrNull(mb.score) ?? -1) - (numOrNull(ma.score) ?? -1);
    });
  }

  function hydrateTierCounts() {
    const counts = { ALL: districtFeatures.length, better: 0, moderate: 0, limited: 0, major: 0 };
    districtFeatures.forEach((f) => {
      const key = getActiveMetricForFeature(f.properties).tier.key;
      if (key in counts) counts[key] += 1;
    });
    Object.entries({
      countAll: counts.ALL,
      countBetter: counts.better,
      countModerate: counts.moderate,
      countLimited: counts.limited,
      countMajor: counts.major
    }).forEach(([id, val]) => {
      const el = document.getElementById(id);
      if (el) el.textContent = String(val);
    });
  }
  hydrateTierCounts();

  // Hydrate 3 Multimodal Mode Overview Cards & Footer strictly from real datasets (zero hardcoded fallbacks)
  (() => {
    const totalFootKm = numOrNull(SAFE_EVAL.total_footway_length_km);
    const distFootSegs = numOrNull(SAFE_EVAL.district_footway_segments ?? SAFE_EVAL.total_footway_segments);
    const wcKm = numOrNull(SAFE_EVAL.verified_wheelchair_km);
    const wcSegs = numOrNull(SAFE_EVAL.verified_wheelchair_segments);
    const unvKm = numOrNull(SAFE_EVAL.walkable_unverified_km);
    const unvSegs = numOrNull(SAFE_EVAL.walkable_unverified_segments);
    const inaccKm = numOrNull(SAFE_EVAL.inaccessible_km);
    const inaccSegs = numOrNull(SAFE_EVAL.inaccessible_segments);
    const bikeKm = numOrNull(SAFE_EVAL.bicycle_shared_evidence_km);
    const bikeSegs = numOrNull(SAFE_EVAL.bicycle_shared_segments);
    const cycKm = numOrNull(SAFE_EVAL.cycleway_length_km);
    const totalStairs = numOrNull(SAFE_EVAL.total_stair_segments);
    const totalStairKm = numOrNull(SAFE_EVAL.total_stair_length_km);
    const unrampedStairs = numOrNull(SAFE_EVAL.unramped_stair_segments);
    const bikeRampedStairs = numOrNull(SAFE_EVAL.bicycle_ramped_stair_segments);
    const totalCrossings = numOrNull(SAFE_EVAL.total_crossings);
    const wcMean = numOrNull(SAFE_EVAL.mean_wheelchair_accessibility_score ?? SAFE_EVAL.mean_accessibility_score);
    const bikeMean = numOrNull(SAFE_EVAL.mean_bicycle_mobility_score);
    const pedLcc = numOrNull(SAFE_EVAL.mean_pedestrian_lcc_ratio);
    const wcLcc = numOrNull(SAFE_EVAL.mean_wheelchair_lcc_ratio);
    const lift = SAFE_EVAL.spatial_inference_lift || {};
    const artYesPct = numOrNull(lift.arterial_total_yes_pct);
    const artUnkPct = numOrNull(lift.arterial_unknown_pct);
    const traffyOpen = numOrNull(SAFE_TRAFFY_SUMMARY?.open_obstacles ?? SAFE_EVAL.total_open_traffy_unique);
    const bikeObsCount = numOrNull(SAFE_TRAFFY_SUMMARY?.by_category?.bike_lane_obstruction);
    const cvActiveObs = numOrNull(CV_RECON.sqlite_cv_active_open_count);
    const wcTax = SAFE_EVAL.verified_wheelchair_evidence_taxonomy || {};
    const wcOpenTraffyCnt = numOrNull(SAFE_EVAL.verified_wheelchair_open_traffy_count);

    const el = (id) => document.getElementById(id);

    // Walking card
    if (el("walkScoreTag")) el("walkScoreTag").textContent = pedLcc !== null ? `LCC ${(pedLcc * 100).toFixed(1)}%` : "50 districts";
    if (el("walkTotalKm")) el("walkTotalKm").textContent = formatKm(totalFootKm);
    if (el("walkSegsLabel")) el("walkSegsLabel").textContent = distFootSegs !== null ? `${fmtInt(distFootSegs)} mapped segments` : "mapped segments";
    if (el("walkStatList")) {
      el("walkStatList").innerHTML = [
        `<li><span>${evBadgeHtml("Unknown", "ev-unknown")} Walkable unverified</span><strong>${formatKm(unvKm)}</strong></li>`,
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} Crossings mapped</span><strong>${fmtInt(totalCrossings)}</strong></li>`,
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} Stairways (incl. in walk)</span><strong>${fmtInt(totalStairs)} (${formatKm(totalStairKm)})</strong></li>`,
        `<li><span>${evBadgeHtml("Inferred", "ev-inferred")} Arterial sidewalk yes / unk</span><strong>${fmtPct(artYesPct)} / ${fmtPct(artUnkPct)}</strong></li>`
      ].join("");
    }
    if (el("walkDesc")) {
      el("walkDesc").textContent = "All mapped footway, park, crossing, and sidewalk segments across 50 districts. Missing tags stay explicitly Unverified.";
    }

    // Wheelchair card
    const wcPct = (wcKm !== null && totalFootKm !== null && totalFootKm > 0) ? (wcKm / totalFootKm) * 100 : null;
    if (el("wcScoreTag")) el("wcScoreTag").textContent = wcMean !== null ? `Mean ${wcMean.toFixed(1)}/100` : "Score N/A";
    if (el("wcVerifiedKm")) el("wcVerifiedKm").textContent = formatKm(wcKm);
    if (el("wcShareLabel")) {
      el("wcShareLabel").textContent = wcPct !== null
        ? `${wcPct.toFixed(1)}% of mapped paths (${fmtInt(wcSegs)} segs)`
        : "verified step-free";
    }
    if (el("wcStatList")) {
      const openTxt = traffyOpen !== null
        ? (cvActiveObs !== null ? `${fmtInt(traffyOpen)} Traffy + ${fmtInt(cvActiveObs)} CV` : `${fmtInt(traffyOpen)} Traffy`)
        : "Unavailable";
      el("wcStatList").innerHTML = [
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} / ${evBadgeHtml("Inferred", "ev-inferred")} Verified split</span><strong>${formatKm(wcTax.measured_km)} / ${formatKm(wcTax.inferred_km)}</strong></li>`,
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} Blocked &lt;1.5m / stairs</span><strong>${fmtInt(inaccSegs)} (${formatKm(inaccKm)}) + ${fmtInt(unrampedStairs)}</strong></li>`,
        `<li><span>${evBadgeHtml("Reported", "ev-reported")} Open barrier reports</span><strong>${openTxt}</strong></li>`,
        `<li><span>${evBadgeHtml("Inferred", "ev-inferred")} Mean WC continuity (LCC)</span><strong>${wcLcc !== null ? `${(wcLcc * 100).toFixed(1)}%` : "—"}</strong></li>`
      ].join("");
    }
    if (el("wcDesc")) {
      el("wcDesc").textContent = wcOpenTraffyCnt !== null
        ? `Bike lanes excluded (0% weight). Note: ${fmtInt(wcOpenTraffyCnt)} non-CV verified segments still carry open Traffy reports nearby.`
        : "Bike lanes and stair bike channels are strictly excluded from wheelchair scoring and routing.";
    }

    // Cycling card
    const bikePct = (bikeKm !== null && totalFootKm !== null && totalFootKm > 0) ? (bikeKm / totalFootKm) * 100 : null;
    if (el("bikeScoreTag")) el("bikeScoreTag").textContent = bikeMean !== null ? `Mean ${bikeMean.toFixed(1)}/100` : "Score N/A";
    if (el("bikeTotalKm")) el("bikeTotalKm").textContent = formatKm(bikeKm);
    if (el("bikeShareLabel")) {
      el("bikeShareLabel").textContent = bikePct !== null
        ? `${bikePct.toFixed(1)}% of mapped paths (${fmtInt(bikeSegs)} segs)`
        : "bike & shared paths";
    }
    if (el("bikeStatList")) {
      el("bikeStatList").innerHTML = [
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} Dedicated cycleways</span><strong>${formatKm(cycKm)}</strong></li>`,
        `<li><span>${evBadgeHtml("Measured", "ev-measured")} Stair bike channels</span><strong>${fmtInt(bikeRampedStairs)} stairs</strong></li>`,
        `<li><span>${evBadgeHtml("Reported", "ev-reported")} Bike-lane Traffy reports</span><strong>${fmtInt(bikeObsCount)}</strong></li>`,
        `<li><span>${evBadgeHtml("Inferred", "ev-inferred")} Wheelchair score boost</span><strong>0% (isolated)</strong></li>`
      ].join("");
    }
    if (el("bikeDesc")) {
      el("bikeDesc").textContent = "Dedicated cycleways, bike-shared corridors, and ramp:bicycle=yes stair channels — evaluated separately from wheelchair access.";
    }

    // Layer labels & footer
    if (el("layerUnverifiedLabel")) {
      el("layerUnverifiedLabel").textContent = unvKm !== null
        ? `Walkable unverified paths (${formatKm(unvKm)})`
        : "Walkable unverified paths";
    }
    if (el("layerBikeLabel")) {
      el("layerBikeLabel").textContent = bikeKm !== null
        ? `Bike/shared lanes (${formatKm(bikeKm)}, isolated)`
        : "Bike/shared lanes (isolated)";
    }
    if (el("footerStatsSpan")) {
      const parts = [];
      if (SAFE_EVAL.districts_evaluated) parts.push(`${fmtInt(SAFE_EVAL.districts_evaluated)} districts`);
      if (totalFootKm !== null) parts.push(`${formatKm(totalFootKm)} mapped paths`);
      if (totalCrossings !== null) parts.push(`${fmtInt(totalCrossings)} crossings`);
      if (totalStairs !== null) parts.push(`${fmtInt(totalStairs)} stairways`);
      el("footerStatsSpan").textContent = parts.join(" · ");
    }
  })();

  // Populate Top 5 / Bottom 5 for active ranking lens
  function renderRankButtons(containerId, items) {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.innerHTML = items.map((f) => {
      const p = f.properties;
      const m = getActiveMetricForFeature(p);
      return `
        <button type="button" class="rank-row" data-district="${esc(p.district_name_en)}">
          <span class="rank-row-left">
            <span class="rank-num mono">#${esc(m.rank ?? "—")}</span>
            <span class="rank-name">${esc(p.district_name_en)}</span>
          </span>
          <span class="tier-pill ${m.tier.pillClass} mono">${m.score !== null ? `${m.score}${m.unit === "%" ? "%" : ""}` : "—"}</span>
        </button>
      `;
    }).join("");
  }

  function updateLegendScoreRow() {
    const titleEl = document.getElementById("legendScoreTitle");
    const rowEl = document.getElementById("legendScoreRow");
    if (!rowEl) return;
    if (activeLens === "bicycle") {
      rowEl.innerHTML = `
        <span class="legend-group-label" id="legendScoreTitle">Cycling</span>
        <span class="legend-item"><span class="legend-box" style="background:#c2410c;"></span>60+</span>
        <span class="legend-item"><span class="legend-box" style="background:#fb923c;"></span>40–59</span>
        <span class="legend-item"><span class="legend-box" style="background:#fed7aa;"></span>20–39</span>
        <span class="legend-item"><span class="legend-box" style="background:#f1f5f9;"></span>&lt;20</span>
      `;
    } else if (activeLens === "coverage") {
      rowEl.innerHTML = `
        <span class="legend-group-label" id="legendScoreTitle">Coverage</span>
        <span class="legend-item"><span class="legend-box" style="background:#0f766e;"></span>High ≥70%</span>
        <span class="legend-item"><span class="legend-box" style="background:#5eead4;"></span>Mod 45–69%</span>
        <span class="legend-item"><span class="legend-box" style="background:#cbd5e1;"></span>Sparse &lt;45%</span>
      `;
    } else {
      rowEl.innerHTML = `
        <span class="legend-group-label" id="legendScoreTitle">WC Score</span>
        <span class="legend-item"><span class="legend-box" style="background:#0369a1;"></span>60+</span>
        <span class="legend-item"><span class="legend-box" style="background:#7dd3fc;"></span>50–59</span>
        <span class="legend-item"><span class="legend-box" style="background:#fbbf24;"></span>45–49</span>
        <span class="legend-item"><span class="legend-box" style="background:#be123c;"></span>&lt;45</span>
      `;
    }
    if (titleEl) titleEl.setAttribute("data-lens", activeLens);
  }

  function applyActiveLens(lensKey) {
    if (!["wheelchair", "bicycle", "coverage"].includes(lensKey)) return;
    activeLens = lensKey;
    document.querySelectorAll("#lensSwitchRow .seg-btn[data-lens]").forEach((btn) => {
      const on = btn.dataset.lens === lensKey;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", String(on));
    });
    document.querySelectorAll('input[name="choroplethLens"]').forEach((r) => {
      r.checked = r.value === lensKey;
    });

    const sorted = getSortedByActiveLens();
    const topTitle = document.getElementById("topRankTitle");
    const botTitle = document.getElementById("bottomRankTitle");
    const topBadge = document.getElementById("topRankBadge");
    const botBadge = document.getElementById("bottomRankBadge");
    if (lensKey === "bicycle") {
      if (topTitle) topTitle.textContent = "Highest cycling scores";
      if (botTitle) botTitle.textContent = "Lowest cycling scores";
      if (topBadge) topBadge.textContent = "60+";
      if (botBadge) botBadge.textContent = "Sparse";
    } else if (lensKey === "coverage") {
      if (topTitle) topTitle.textContent = "Most mapped districts";
      if (botTitle) botTitle.textContent = "Sparsest OSM records";
      if (topBadge) topBadge.textContent = "≥70%";
      if (botBadge) botBadge.textContent = "<45%";
    } else {
      if (topTitle) topTitle.textContent = "Highest wheelchair scores";
      if (botTitle) botTitle.textContent = "Lowest wheelchair scores";
      if (topBadge) topBadge.textContent = "60+";
      if (botBadge) botBadge.textContent = "<45";
    }
    renderRankButtons("topFiveList", sorted.slice(0, 5));
    renderRankButtons("bottomFiveList", sorted.slice(-5));
    hydrateTierCounts();
    renderDistrictList();
    refreshAllDistrictStyles();
    updateLegendScoreRow();
  }

  // Responsive Legend Default State (open on tablet/desktop, collapsed on narrow phone)
  const mapLegend = document.getElementById("mapLegend");
  if (mapLegend && window.innerWidth < 640) {
    mapLegend.removeAttribute("open");
  }

  // Initialize Leaflet Map
  const map = L.map("map", {
    center: DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
    zoomControl: false,
    preferCanvas: true
  });

  const basemaps = {
    esri_light: L.layerGroup([
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", { attribution: "Tiles &copy; Esri", maxZoom: 16 }),
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}", { maxZoom: 16 })
    ]),
    esri_street: L.layerGroup([
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", { attribution: "Tiles &copy; Esri", maxZoom: 19 })
    ]),
    esri_sat: L.layerGroup([
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "Tiles &copy; Esri, Maxar", maxZoom: 19 })
    ]),
    esri_dark: L.layerGroup([
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", { attribution: "Tiles &copy; Esri", maxZoom: 16 }),
      L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", { maxZoom: 16 })
    ])
  };
  let currentBasemapKey = "esri_light";
  basemaps.esri_light.addTo(map);

  document.querySelectorAll('input[name="basemap"]').forEach((radio) => {
    radio.addEventListener("change", (e) => {
      const key = e.target.value;
      if (!e.target.checked || !basemaps[key] || key === currentBasemapKey) return;
      map.removeLayer(basemaps[currentBasemapKey]);
      currentBasemapKey = key;
      basemaps[key].addTo(map);
    });
  });

  // Layer Groups
  const districtLayerGroup = L.layerGroup().addTo(map);
  const verifiedWCLayerGroup = L.layerGroup().addTo(map);
  const stairsAndNarrowLayerGroup = L.layerGroup().addTo(map);
  const cvGtLayerGroup = L.layerGroup().addTo(map);
  const bikeSharedLayerGroup = L.layerGroup();
  const walkableLayerGroup = L.layerGroup();
  const obstaclesLayerGroup = L.layerGroup();
  const activeRouteLayerGroup = L.layerGroup().addTo(map);

  let selectedDistrictName = null;
  let activeTierFilter = "ALL";
  let pickMode = null; // null | "origin" | "dest"
  let navOrigin = null;
  let navDest = null;
  let liveApiReady = false;
  let obsCategoryFilter = "all";
  let obsSourceFilter = "all";
  let obsOpenOnly = true;
  let obsFetchController = null;
  let obsFetchTimer = null;
  let obsSummaryLoaded = false;
  const obstacleMarkerMap = new Map();
  const districtFeatureMap = {};

  const mapStatusPill = document.getElementById("mapStatusPill");
  const btnMapInspectJump = document.getElementById("btnMapInspectJump");
  function setStatusPill(text) {
    if (mapStatusPill) mapStatusPill.textContent = text;
  }

  function updateJourneyStrip(stepNum) {
    document.querySelectorAll(".journey-step").forEach((li) => {
      li.classList.toggle("is-active", Number(li.dataset.journey) === Number(stepNum));
    });
  }

  function activateTab(tabKey, opts = {}) {
    const { scrollOnMobile = false } = opts;
    document.querySelectorAll(".inspector-tab[data-tab]").forEach((btn) => {
      const isActive = btn.dataset.tab === tabKey;
      btn.classList.toggle("active", isActive);
      btn.setAttribute("aria-selected", String(isActive));
      btn.tabIndex = isActive ? 0 : -1;
    });
    const panels = {
      area: document.getElementById("panelArea"),
      barriers: document.getElementById("panelBarriers"),
      plan: document.getElementById("panelPlan")
    };
    Object.entries(panels).forEach(([k, panel]) => {
      if (panel) panel.hidden = k !== tabKey;
    });
    updateJourneyStrip(tabKey === "area" ? 2 : (tabKey === "barriers" ? 3 : 4));
    if (scrollOnMobile && window.innerWidth < 1024) {
      scrollToElement(document.getElementById("inspectorCard"), "start");
    }
  }

  document.getElementById("btnMobileBackToMap")?.addEventListener("click", () => {
    scrollToElement(document.getElementById("mapShell"), "start");
  });

  btnMapInspectJump?.addEventListener("click", () => {
    activateTab("area", { scrollOnMobile: true });
  });

  document.querySelectorAll(".inspector-tab[data-tab]").forEach((tab) => {
    tab.addEventListener("click", () => activateTab(tab.dataset.tab));
    tab.addEventListener("keydown", (e) => {
      const tabs = Array.from(document.querySelectorAll(".inspector-tab[data-tab]"));
      const idx = tabs.indexOf(tab);
      let nextIdx = -1;
      if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
      else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = tabs.length - 1;
      if (nextIdx >= 0) {
        e.preventDefault();
        tabs[nextIdx].focus();
        activateTab(tabs[nextIdx].dataset.tab);
      }
    });
  });

  // District Polygons
  function getPolygonFillOpacity(isActive, matchesFilter) {
    if (!matchesFilter) return 0.06;
    const z = map.getZoom();
    const base = z >= 15 ? 0.12 : z >= 13 ? 0.26 : 0.46;
    return isActive ? Math.min(0.68, base + 0.20) : base;
  }

  function styleDistrictFeature(feat, isHovered = false) {
    const p = feat.properties;
    const m = getActiveMetricForFeature(p);
    const isSel = selectedDistrictName === p.district_name_en;
    const matches = activeTierFilter === "ALL" || m.tier.key === activeTierFilter;
    return {
      fillColor: m.tier.fill,
      color: isSel || isHovered ? "#0f172a" : m.tier.stroke,
      weight: isSel ? 2.5 : isHovered ? 2.0 : 1.0,
      opacity: matches ? 0.88 : 0.28,
      fillOpacity: getPolygonFillOpacity(isSel || isHovered, matches)
    };
  }

  const geojsonDistricts = L.geoJSON(DISTRICTS_GEOJSON, {
    style: (feat) => styleDistrictFeature(feat, false),
    onEachFeature: (feat, layer) => {
      const p = feat.properties;
      districtFeatureMap[p.district_name_en] = { feat, layer };
      layer.on("mouseover", () => {
        if (!isCoarsePointer) {
          const m = getActiveMetricForFeature(p);
          layer.setStyle(styleDistrictFeature(feat, true));
          setStatusPill(`${p.district_name_en} · WC ${p._displayScore ?? "—"} · Bike ${p._bikeDisplayScore ?? "—"} · Cov ${p._coverage.pct ?? "—"}% (${m.label})`);
        }
      });
      layer.on("mouseout", () => layer.setStyle(styleDistrictFeature(feat, false)));
      layer.on("click", () => {
        if (pickMode) return;
        selectDistrict(p.district_name_en, { panMap: false, switchTab: true });
      });
    }
  }).addTo(districtLayerGroup);

  function refreshAllDistrictStyles() {
    geojsonDistricts.eachLayer((layer) => {
      if (layer.feature) layer.setStyle(styleDistrictFeature(layer.feature, false));
    });
  }
  map.on("zoomend", refreshAllDistrictStyles);

  // Wire lens switcher & radio buttons
  document.getElementById("lensSwitchRow")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".seg-btn[data-lens]");
    if (btn) applyActiveLens(btn.dataset.lens);
  });
  document.querySelectorAll('input[name="choroplethLens"]').forEach((r) => {
    r.addEventListener("change", (e) => {
      if (e.target.checked) applyActiveLens(e.target.value);
    });
  });

  function bindTouchFriendlyInfo(layer, html) {
    layer.bindTooltip(html, { className: "bkk-tooltip", sticky: true });
    layer.bindPopup(html);
  }

  // Verified Wheelchair Paths (Emerald) with Measured / Inferred / Reported badges
  L.geoJSON(VERIFIED_WC_GEOJSON, {
    style: { color: "#059669", weight: isCoarsePointer ? 4.8 : 3.5, opacity: 0.95 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const srcInfo = SOURCE_PROVENANCE[p.wheelchair_evidence_source] || { badge: "ev-inferred", tag: "Inferred", label: "Verified path" };
      const widthText = p.width_m != null && Number.isFinite(Number(p.width_m))
        ? ` · ${Number(p.width_m).toFixed(2)} m (${p.width_status === "cv_measured" ? "CV width" : "OSM/audit"})`
        : "";
      const surf = p.surface && p.surface !== "unknown" ? ` · ${String(p.surface).replace(/_/g, " ")}` : "";
      const openTraffy = numOrNull(p.traffy_open_count) || 0;
      const traffyHtml = openTraffy > 0
        ? `<div class="tip-sub" style="color:#b45309;">${evBadgeHtml("Reported", "ev-reported")} ${openTraffy} open Traffy report(s) nearby.</div>`
        : `<div class="tip-sub">Check locally for temporary obstructions.</div>`;
      bindTouchFriendlyInfo(
        l,
        `<div class="popup-ev-row">${evBadgeHtml(srcInfo.tag, srcInfo.badge)}<span class="popup-title">${esc(srcInfo.label)}</span></div>` +
        `<div class="tip-sub">${esc(p.name || "Accessible footpath")}${esc(widthText)}${esc(surf)}</div>${traffyHtml}`
      );
    }
  }).addTo(verifiedWCLayerGroup);

  // Mapped Permanent Barriers: Stairways + Narrow (<1.50m) Footways
  L.geoJSON(STAIRS_GEOJSON, {
    style: { color: "#dc2626", weight: isCoarsePointer ? 4.8 : 3.5, opacity: 0.9 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const steps = p.step_count ? `${esc(p.step_count)} steps` : "Stairway";
      const isBikeRamp = p.ramp_bicycle === "yes" && p.wheelchair !== "yes";
      const rampText = p.ramp === "yes" && p.wheelchair === "yes"
        ? "Wheelchair ramp tagged"
        : (isBikeRamp ? "Bicycle channel only — unsafe for wheelchair" : "No wheelchair ramp");
      bindTouchFriendlyInfo(
        l,
        `<div class="popup-ev-row">${evBadgeHtml("Measured", "ev-measured")}<span class="popup-title">Mapped stairway barrier</span></div>` +
        `<div class="tip-sub">${esc(p.name || "Pedestrian steps")} · ${steps} · ${esc(rampText)}</div>`
      );
    }
  }).addTo(stairsAndNarrowLayerGroup);

  L.geoJSON(SAFE_NARROW_GEOJSON, {
    style: { color: "#b91c1c", weight: isCoarsePointer ? 4.5 : 3, dashArray: "5 4", opacity: 0.9 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const isCvW = p.width_status === "cv_measured";
      const badge = isCvW ? evBadgeHtml("Reported", "ev-reported") : evBadgeHtml("Measured", "ev-measured");
      const srcLabel = isCvW ? "CV width <1.50 m" : (p.width_m != null ? "OSM width <1.50 m" : "OSM wheelchair=no");
      const wm = p.width_m != null && Number.isFinite(Number(p.width_m))
        ? `${Number(p.width_m).toFixed(2)} m wide (&lt;1.50 m minimum)`
        : "Tagged inaccessible for wheelchairs";
      bindTouchFriendlyInfo(
        l,
        `<div class="popup-ev-row">${badge}<span class="popup-title">${esc(srcLabel)}</span></div>` +
        `<div class="tip-sub">${esc(p.name || "Footpath")} · ${wm}</div>`
      );
    }
  }).addTo(stairsAndNarrowLayerGroup);

  // Field Audit Spots (Violet)
  L.geoJSON(CV_GT_GEOJSON, {
    pointToLayer: (_, latlng) => L.circleMarker(latlng, {
      radius: isCoarsePointer ? 9 : 7,
      fillColor: "#7c3aed",
      color: "#ffffff",
      weight: 2,
      opacity: 1,
      fillOpacity: 0.95
    }),
    style: { color: "#7c3aed", weight: isCoarsePointer ? 6 : 5, opacity: 0.95 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const title = p.name_en || p.name || "Field check spot";
      const widthText = p.width_m ? `${Number(p.width_m).toFixed(2)} m wide` : "Checked width";
      const curbText = p.kerb === "flush" ? "Flush paving" : (p.kerb === "lowered" ? "Lowered curb" : "Checked curb");
      bindTouchFriendlyInfo(
        l,
        `<div class="popup-ev-row">${evBadgeHtml("Measured", "ev-measured")}<span class="popup-title">Street View field audit</span></div>` +
        `<div class="tip-sub">${esc(title)} · ${esc(widthText)} · ${esc(curbText)}</div>`
      );
    }
  }).addTo(cvGtLayerGroup);

  // Bike & Shared Lanes (Isolated from Wheelchair)
  L.geoJSON(BIKE_SHARED_GEOJSON, {
    style: { color: "#ea580c", weight: isCoarsePointer ? 4 : 2.5, dashArray: "6 5", opacity: 0.88 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const kind = p.target_type === "cycleway" ? "Dedicated cycleway" : "Shared bike/ped corridor";
      bindTouchFriendlyInfo(
        l,
        `<div class="popup-ev-row">${evBadgeHtml("Measured", "ev-measured")}<span class="popup-title">${esc(kind)} (not WC-verified)</span></div>` +
        `<div class="tip-sub">${esc(p.name || "Shared corridor")} · Excluded from wheelchair score &amp; routing.</div>`
      );
    }
  }).addTo(bikeSharedLayerGroup);

  // Lazy-Loaded Unverified Footpaths
  let walkableRendered = false;
  let walkableLoading = false;
  function initWalkableLayer(geojsonData) {
    if (walkableRendered || !geojsonData) return;
    L.geoJSON(geojsonData, {
      style: { color: "#64748b", weight: isCoarsePointer ? 2.8 : 1.5, opacity: 0.65 },
      onEachFeature: (f, l) => {
        const p = f.properties || {};
        bindTouchFriendlyInfo(
          l,
          `<div class="popup-ev-row">${evBadgeHtml("Unknown", "ev-unknown")}<span class="popup-title">Walkable unverified path</span></div>` +
          `<div class="tip-sub">${esc(p.name || "Mapped footpath")} · Missing width or curb-ramp details.</div>`
        );
      }
    }).addTo(walkableLayerGroup);
    walkableRendered = true;
  }

  function ensureWalkableLayerLoaded() {
    if (walkableRendered) {
      map.addLayer(walkableLayerGroup);
      updateLegendVisibility();
      return;
    }
    if (window.__WALKABLE_FW_DATA) {
      initWalkableLayer(window.__WALKABLE_FW_DATA);
      map.addLayer(walkableLayerGroup);
      updateLegendVisibility();
      return;
    }
    if (walkableLoading) return;
    walkableLoading = true;
    setStatusPill("Loading unverified footpaths...");
    const s = document.createElement("script");
    s.src = "data/walkable_footways.js";
    s.onload = () => {
      walkableLoading = false;
      if (window.__WALKABLE_FW_DATA) {
        initWalkableLayer(window.__WALKABLE_FW_DATA);
        map.addLayer(walkableLayerGroup);
        updateLegendVisibility();
        setStatusPill("Unverified footpaths layer loaded");
      }
    };
    s.onerror = () => {
      walkableLoading = false;
      const toggle = document.getElementById("toggleWalkable");
      if (toggle) toggle.checked = false;
      updateLegendVisibility();
      setStatusPill(window.location.protocol === "file:" ? "Unverified paths layer needs HTTP server" : "Could not load unverified paths");
    };
    document.head.appendChild(s);
  }

  const pillVerified = document.getElementById("pillVerified");
  const pillStairsNarrow = document.getElementById("pillStairsNarrow");
  const pillBikeQuick = document.getElementById("pillBikeQuick");
  const pillWalkingQuick = document.getElementById("pillWalkingQuick");
  const pillReportedBarriers = document.getElementById("pillReportedBarriers");
  const toggleObstaclesPanel = document.getElementById("toggleObstaclesPanel");
  const toggleBikeShared = document.getElementById("toggleBikeShared");

  function setBikeOverlayEnabled(on) {
    pillBikeQuick?.classList.toggle("active", on);
    pillBikeQuick?.setAttribute("aria-pressed", String(on));
    if (toggleBikeShared) toggleBikeShared.checked = on;
    if (on) map.addLayer(bikeSharedLayerGroup);
    else map.removeLayer(bikeSharedLayerGroup);
    updateLegendVisibility();
  }

  function updateLegendVisibility() {
    const legMap = {
      wc: pillVerified?.classList.contains("active"),
      stairs: pillStairsNarrow?.classList.contains("active"),
      obstacles: pillReportedBarriers?.classList.contains("active"),
      audit: document.getElementById("toggleCvGt")?.checked,
      bike: toggleBikeShared?.checked,
      unverified: document.getElementById("toggleWalkable")?.checked
    };
    Object.entries(legMap).forEach(([key, isOn]) => {
      const item = document.querySelector(`.legend-item[data-leg="${key}"]`);
      if (item) item.classList.toggle("is-hidden", !isOn);
    });
  }

  pillVerified?.addEventListener("click", () => {
    const on = !pillVerified.classList.contains("active");
    pillVerified.classList.toggle("active", on);
    pillVerified.setAttribute("aria-pressed", String(on));
    if (on) map.addLayer(verifiedWCLayerGroup);
    else map.removeLayer(verifiedWCLayerGroup);
    updateLegendVisibility();
  });

  pillStairsNarrow?.addEventListener("click", () => {
    const on = !pillStairsNarrow.classList.contains("active");
    pillStairsNarrow.classList.toggle("active", on);
    pillStairsNarrow.setAttribute("aria-pressed", String(on));
    if (on) map.addLayer(stairsAndNarrowLayerGroup);
    else map.removeLayer(stairsAndNarrowLayerGroup);
    updateLegendVisibility();
  });

  pillBikeQuick?.addEventListener("click", () => {
    setBikeOverlayEnabled(!pillBikeQuick.classList.contains("active"));
  });

  const toggleWalkable = document.getElementById("toggleWalkable");
  function setWalkingOverlayEnabled(on) {
    if (!toggleWalkable) return;
    toggleWalkable.checked = on;
    pillWalkingQuick?.classList.toggle("active", on);
    pillWalkingQuick?.setAttribute("aria-pressed", String(on));
    if (on) ensureWalkableLayerLoaded();
    else {
      map.removeLayer(walkableLayerGroup);
      updateLegendVisibility();
    }
  }
  pillWalkingQuick?.addEventListener("click", () => {
    setWalkingOverlayEnabled(!toggleWalkable?.checked);
  });

  document.getElementById("toggleDistricts")?.addEventListener("change", (e) => {
    if (e.target.checked) map.addLayer(districtLayerGroup);
    else map.removeLayer(districtLayerGroup);
  });
  document.getElementById("toggleCvGt")?.addEventListener("change", (e) => {
    if (e.target.checked) map.addLayer(cvGtLayerGroup);
    else map.removeLayer(cvGtLayerGroup);
    updateLegendVisibility();
  });
  toggleBikeShared?.addEventListener("change", (e) => {
    setBikeOverlayEnabled(Boolean(e.target.checked));
  });
  toggleWalkable?.addEventListener("change", (e) => {
    const on = Boolean(e.target.checked);
    pillWalkingQuick?.classList.toggle("active", on);
    pillWalkingQuick?.setAttribute("aria-pressed", String(on));
    if (on) ensureWalkableLayerLoaded();
    else {
      map.removeLayer(walkableLayerGroup);
      updateLegendVisibility();
    }
  });
  updateLegendVisibility();

  // Map Zoom & Reset
  document.getElementById("btnZoomIn")?.addEventListener("click", () => map.zoomIn());
  document.getElementById("btnZoomOut")?.addEventListener("click", () => map.zoomOut());
  document.getElementById("btnResetMap")?.addEventListener("click", () => {
    map.setView(DEFAULT_CENTER, DEFAULT_ZOOM, { animate: !prefersReducedMotion });
    setStatusPill("Bangkok overview · 50 districts");
  });

  // Layers Popover + Mobile Backdrop Scrim
  const btnLayers = document.getElementById("btnLayers");
  const layersPopover = document.getElementById("layersPopover");
  const btnCloseLayers = document.getElementById("btnCloseLayers");
  const mobilePopoverScrim = document.getElementById("mobilePopoverScrim");
  function setLayersOpen(open) {
    if (!btnLayers || !layersPopover) return;
    btnLayers.setAttribute("aria-expanded", String(open));
    layersPopover.hidden = !open;
    if (mobilePopoverScrim) {
      mobilePopoverScrim.hidden = !(open && window.innerWidth < 768);
    }
  }
  btnLayers?.addEventListener("click", (e) => {
    e.stopPropagation();
    setLayersOpen(layersPopover.hidden);
  });
  btnCloseLayers?.addEventListener("click", () => {
    setLayersOpen(false);
    btnLayers?.focus();
  });
  mobilePopoverScrim?.addEventListener("click", () => {
    setLayersOpen(false);
    btnLayers?.focus();
  });
  document.addEventListener("click", (e) => {
    if (layersPopover && !layersPopover.hidden && !e.target.closest(".layers-wrap")) {
      setLayersOpen(false);
    }
    if (districtDrawer && !districtDrawer.hidden && window.innerWidth >= 1024 && !e.target.closest(".step-search-card")) {
      setDrawerOpen(false);
    }
  });

  // Step 1: Search & District Drawer
  const searchAreaInput = document.getElementById("searchAreaInput");
  const btnToggleDistrictDrawer = document.getElementById("btnToggleDistrictDrawer");
  const btnCloseDrawer = document.getElementById("btnCloseDrawer");
  const districtDrawer = document.getElementById("districtDrawer");
  const districtListEl = document.getElementById("districtList");

  function setDrawerOpen(open) {
    if (!districtDrawer || !btnToggleDistrictDrawer) return;
    districtDrawer.hidden = !open;
    btnToggleDistrictDrawer.setAttribute("aria-expanded", String(open));
  }
  btnToggleDistrictDrawer?.addEventListener("click", () => setDrawerOpen(districtDrawer.hidden));
  btnCloseDrawer?.addEventListener("click", () => {
    setDrawerOpen(false);
    btnToggleDistrictDrawer?.focus();
  });

  document.getElementById("btnHeroExplore")?.addEventListener("click", (e) => {
    e.preventDefault();
    scrollToElement(document.getElementById("explorer"), "start");
    setTimeout(() => searchAreaInput?.focus({ preventScroll: true }), 260);
  });

  document.querySelectorAll(".quick-chip[data-quick-district]").forEach((chip) => {
    chip.addEventListener("click", () => {
      const dist = chip.dataset.quickDistrict;
      const latlon = chip.dataset.quickLatlon ? chip.dataset.quickLatlon.split(",").map(Number) : null;
      const zoom = Number(chip.dataset.quickZoom || 15);
      selectDistrict(dist, { panMap: true, customLatLon: latlon, customZoom: zoom, switchTab: true });
      scrollToElement(document.getElementById("explorer"), "start");
    });
  });

  function getHubMatchForDistrict(nameEn, q) {
    if (!q) return null;
    const info = DISTRICT_HUBS_INDEX[nameEn];
    if (!info) return null;
    return info.keywords.some((kw) => kw.toLowerCase().includes(q) || q.includes(kw.toLowerCase())) ? info : null;
  }

  function renderDistrictList() {
    const q = (searchAreaInput?.value || "").trim().toLowerCase();
    const sorted = getSortedByActiveLens();
    const filtered = sorted.filter((f) => {
      const p = f.properties;
      const m = getActiveMetricForFeature(p);
      const directMatch =
        String(p.district_name_en || "").toLowerCase().includes(q) ||
        String(p.name || "").toLowerCase().includes(q);
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const matchTier = activeTierFilter === "ALL" || m.tier.key === activeTierFilter;
      return (!q || directMatch || Boolean(hubMatch)) && matchTier;
    });

    const countText = document.getElementById("drawerCountText");
    if (countText) countText.textContent = `Showing ${filtered.length} of ${sorted.length} districts`;

    if (!districtListEl) return;
    if (filtered.length === 0) {
      districtListEl.innerHTML = `<div class="d-empty">No district matched "<strong>${esc(q)}</strong>". Try Asok, Silom, Yaowarat, or Thawi Watthana.</div>`;
      return;
    }

    districtListEl.innerHTML = filtered.map((f) => {
      const p = f.properties;
      const m = getActiveMetricForFeature(p);
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const focusAttr = hubMatch?.focusLatLon ? esc(JSON.stringify(hubMatch.focusLatLon)) : "";
      const isActive = selectedDistrictName === p.district_name_en;
      return `
        <button type="button" class="district-item${isActive ? " active" : ""}" data-name="${esc(p.district_name_en)}" data-focus="${focusAttr}" aria-pressed="${isActive}">
          <span class="d-item-left">
            <span class="tier-dot" style="background:${m.tier.fill};" aria-hidden="true"></span>
            <span class="d-item-text">
              <span class="d-item-name">#${esc(m.rank ?? "—")} ${esc(p.district_name_en)}</span>
              <span class="d-item-sub"><span lang="th">${esc(p.name)}</span> · WC ${p._displayScore ?? "—"} · Bike ${p._bikeDisplayScore ?? "—"}</span>
              ${hubMatch ? `<span class="d-item-hub">${esc(hubMatch.label)}</span>` : ""}
            </span>
          </span>
          <span class="tier-pill ${m.tier.pillClass} mono">${m.score !== null ? `${m.score}${m.unit === "%" ? "%" : ""}` : "—"}</span>
        </button>
      `;
    }).join("");
  }

  districtListEl?.addEventListener("click", (e) => {
    const btn = e.target.closest(".district-item");
    if (!btn) return;
    const focusVal = btn.dataset.focus ? JSON.parse(btn.dataset.focus) : null;
    selectDistrict(btn.dataset.name, { panMap: true, customLatLon: focusVal, customZoom: 15, switchTab: true });
    setDrawerOpen(false);
  });

  searchAreaInput?.addEventListener("input", () => {
    renderDistrictList();
    if (searchAreaInput.value.trim().length > 0 && districtDrawer?.hidden) setDrawerOpen(true);
  });

  document.getElementById("tierFilterRow")?.addEventListener("click", (e) => {
    const chip = e.target.closest(".filter-chip[data-tier]");
    if (!chip) return;
    activeTierFilter = chip.dataset.tier;
    document.querySelectorAll(".filter-chip[data-tier]").forEach((btn) => {
      const active = btn === chip;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    renderDistrictList();
    refreshAllDistrictStyles();
  });

  // Step 2: Area Conditions Detail
  const areaOverviewState = document.getElementById("areaOverviewState");
  const areaDetailState = document.getElementById("areaDetailState");

  document.getElementById("btnBackToOverview")?.addEventListener("click", () => {
    selectedDistrictName = null;
    if (areaOverviewState) areaOverviewState.hidden = false;
    if (areaDetailState) areaDetailState.hidden = true;
    btnMapInspectJump?.classList.add("is-hidden");
    refreshAllDistrictStyles();
    renderDistrictList();
    setStatusPill("Bangkok overview · 50 districts");
  });

  document.getElementById("btnZoomDistrict")?.addEventListener("click", () => {
    if (selectedDistrictName && districtFeatureMap[selectedDistrictName]) {
      map.fitBounds(districtFeatureMap[selectedDistrictName].layer.getBounds(), { maxZoom: 14, animate: !prefersReducedMotion });
    }
  });

  document.getElementById("panelArea")?.addEventListener("click", (e) => {
    const rankBtn = e.target.closest(".rank-row[data-district]");
    if (rankBtn) {
      selectDistrict(rankBtn.dataset.district, { panMap: true, switchTab: true });
      return;
    }
    const helpBtn = e.target.closest(".btn-help-tip");
    if (helpBtn) {
      const tipBox = document.getElementById(helpBtn.getAttribute("aria-controls"));
      if (!tipBox) return;
      const willOpen = tipBox.hidden;
      tipBox.hidden = !willOpen;
      helpBtn.setAttribute("aria-expanded", String(willOpen));
    }
  });

  document.getElementById("btnAreaToBarriers")?.addEventListener("click", () => {
    if (selectedDistrictName && districtFeatureMap[selectedDistrictName]) {
      map.fitBounds(districtFeatureMap[selectedDistrictName].layer.getBounds(), { maxZoom: 14, animate: !prefersReducedMotion });
    }
    setObstaclesEnabled(true);
    activateTab("barriers", { scrollOnMobile: true });
  });

  document.getElementById("btnAreaToPlan")?.addEventListener("click", () => {
    if (selectedDistrictName && !navOrigin && districtFeatureMap[selectedDistrictName]) {
      const c = districtFeatureMap[selectedDistrictName].layer.getBounds().getCenter();
      navOrigin = { lat: Number(c.lat.toFixed(6)), lon: Number(c.lng.toFixed(6)), label: selectedDistrictName };
      if (navOriginInput) navOriginInput.value = selectedDistrictName;
      drawEndpoints();
    }
    activateTab("plan", { scrollOnMobile: true });
  });

  document.getElementById("btnBarriersToPlan")?.addEventListener("click", () => {
    activateTab("plan", { scrollOnMobile: true });
  });

  function renderDistrictConditions(p) {
    const el = (id) => document.getElementById(id);
    if (areaOverviewState) areaOverviewState.hidden = true;
    if (areaDetailState) areaDetailState.hidden = false;

    el("dcRankLine").textContent = `WC #${p.accessibility_rank ?? "—"} · Cycling #${p.bicycle_mobility_rank ?? "—"} of 50 · ${p.district_quadrant || ""}`;
    el("dcTitle").textContent = p.district_name_en;
    el("dcThai").textContent = p.name;

    const scorePill = el("dcScorePill");
    scorePill.className = `tier-pill mono ${p._tier.pillClass}`;
    scorePill.textContent = `WC ${p._displayScore ?? "—"}/100`;

    const bikePill = el("dcBikePill");
    bikePill.textContent = `Bike ${p._bikeDisplayScore ?? "—"}/100`;

    const covBadge = el("dcCoverageBadge");
    covBadge.className = `detail-badge ${p._coverage.cls}`;
    covBadge.textContent = p._coverage.label;

    el("dcSparseNote")?.classList.toggle("is-hidden", p._coverage.pct === null || p._coverage.pct >= 45);

    const hubsEl = el("dcHubs");
    const hubInfo = DISTRICT_HUBS_INDEX[p.district_name_en];
    if (hubInfo) {
      hubsEl.textContent = `Key areas: ${hubInfo.label}`;
      hubsEl.classList.remove("is-hidden");
    } else {
      hubsEl.classList.add("is-hidden");
    }

    const totalKm = numOrNull(p.footway_length_km);
    const verKm = numOrNull(p.verified_wheelchair_km);
    const unvKm = numOrNull(p.walkable_unverified_km);
    const inaccKm = numOrNull(p.inaccessible_km);
    const bikeKm = numOrNull(p.bicycle_shared_km);
    const stairKm = numOrNull(p.stair_length_km);
    const stairsCnt = numOrNull(p.unramped_barrier_stairs ?? p.stair_segments);
    const narrowCnt = numOrNull(p.narrow_barrier_segments);
    const openReports = numOrNull(p.traffy_open_unique_count ?? p.traffy_open_count);
    const totalReports = numOrNull(p.traffy_obstacle_count);
    const wMeas = numOrNull(p.width_measured_segments);
    const wComp = numOrNull(p.width_compliant_segments);
    const wRatio = numOrNull(p.width_compliant_among_measured_ratio);
    const cvWMeas = numOrNull(p.cv_width_measured_ped_segments);
    const cvWComp = numOrNull(p.cv_width_compliant_ped_segments);

    el("dcTakeaway").textContent =
      `Of ${formatKm(totalKm)} mapped paths, ${formatKm(verKm)} are verified wheelchair, ${formatKm(unvKm)} are walkable unverified, ` +
      `${formatKm(inaccKm)} are inaccessible (<1.5 m / wheelchair=no), and ${formatKm(bikeKm)} are bike/shared (excluded from wheelchair scores).`;

    // Stacked class bar from ACTUAL class lengths (zero subtraction)
    if (el("dcClassTotal")) el("dcClassTotal").textContent = formatKm(totalKm);
    const pctOf = (v) => (v !== null && totalKm !== null && totalKm > 0) ? (v / totalKm) * 100 : 0;
    if (el("dcClassBar")) {
      el("dcClassBar").innerHTML = `
        <div class="stacked-seg-verified" style="width:${pctOf(verKm).toFixed(2)}%"></div>
        <div class="stacked-seg-unverified" style="width:${pctOf(unvKm).toFixed(2)}%"></div>
        <div class="stacked-seg-inacc" style="width:${pctOf(inaccKm).toFixed(2)}%"></div>
        <div class="stacked-seg-bike" style="width:${pctOf(bikeKm).toFixed(2)}%"></div>
      `;
    }
    if (el("dcClassList")) {
      el("dcClassList").innerHTML = [
        `<li><span class="dc-class-name">${evBadgeHtml("Meas/Inf", "ev-measured")} Verified WC</span><strong class="mono">${formatKm(verKm)} (${pctOf(verKm).toFixed(1)}%)</strong></li>`,
        `<li><span class="dc-class-name">${evBadgeHtml("Unknown", "ev-unknown")} Walkable unverified</span><strong class="mono">${formatKm(unvKm)} (${pctOf(unvKm).toFixed(1)}%)</strong></li>`,
        `<li><span class="dc-class-name">${evBadgeHtml("Measured", "ev-measured")} Inaccessible / &lt;1.5m</span><strong class="mono">${formatKm(inaccKm)} (${pctOf(inaccKm).toFixed(1)}%)</strong></li>`,
        `<li><span class="dc-class-name">${evBadgeHtml("Isolated", "ev-inferred")} Bike / shared</span><strong class="mono">${formatKm(bikeKm)} (${pctOf(bikeKm).toFixed(1)}%)</strong></li>`,
        `<li><span class="dc-class-name">${evBadgeHtml("Measured", "ev-measured")} Stairways (separate)</span><strong class="mono">${formatKm(stairKm)} (${fmtInt(p.stair_segments)})</strong></li>`
      ].join("");
    }

    const wComplianceVal = (wMeas !== null && wMeas > 0)
      ? `${fmtInt(wComp)} / ${fmtInt(wMeas)} (${wRatio !== null ? `${Math.round(wRatio * 100)}%` : "—"})`
      : "Unknown (0 meas.)";
    const wComplianceSub = cvWMeas !== null && cvWMeas > 0
      ? `Post-CV ped widths: ${fmtInt(cvWComp)} / ${fmtInt(cvWMeas)} ≥1.5m`
      : "OSM / field-audit domain only";

    el("dcStatsGrid").innerHTML = [
      { label: "OSM width ≥1.5m", val: wComplianceVal, sub: wComplianceSub },
      { label: "Stairs & narrow barriers", val: `${fmtInt((stairsCnt ?? 0) + (narrowCnt ?? 0))}`, sub: `${fmtInt(stairsCnt)} un-ramped · ${fmtInt(narrowCnt)} narrow` },
      { label: "Crossings", val: fmtInt(p.crossing_count), sub: `${fmtInt(p.signalized_crossings)} signalized` },
      { label: "Reported barriers", val: `${fmtInt(openReports)} open`, sub: `${fmtInt(totalReports)} seg-linked hits` }
    ].map((s) => `
      <div class="dc-stat-box">
        <span class="dc-stat-label">${esc(s.label)}</span>
        <span class="dc-stat-val mono">${esc(s.val)}</span>
        <span class="dc-stat-sub">${esc(s.sub)}</span>
      </div>
    `).join("");

    const subscores = [
      { id: "tip-cont", label: "Step-free network (25%)", val: getDisplayScore(p.subscore_continuity), help: "Blends real wheelchair LCC continuity (50%), walkable-vs-stair share (35%), and step-free rate (15%)." },
      { id: "tip-cross", label: "Crossing safety (20%)", val: getDisplayScore(p.subscore_crossings), help: "Share of crossings with signals, markings, lowered curbs, and tactile paving." },
      { id: "tip-bar", label: "Stair & obstacle freedom (20%)", val: getDisplayScore(p.subscore_barrier_free), help: "Per-km penalties for un-ramped stairways, narrow (<1.5 m) barriers, physical obstacles, and deduplicated open Traffy reports." },
      { id: "tip-ver", label: "Verified WC paths & width (20%)", val: getDisplayScore(p.subscore_verified_wheelchair), help: "Verified wheelchair share plus OSM/audit measured ≥1.5 m compliance ratio (strictly excluding bike lanes and CV-censored widths)." },
      { id: "tip-cov", label: "Known arterial sidewalk tag (15%)", val: getDisplayScore(p.subscore_coverage), help: "Bayesian-shrunk share of known arterial roads with confirmed sidewalks (80%) plus log-damped footway-to-road ratio (20%)." }
    ];
    el("dcSubscores").innerHTML = subscores.map((s) => `
      <div>
        <div class="subscore-head">
          <span class="subscore-label-wrap">
            <span>${esc(s.label)}</span>
            <button type="button" class="btn-help-tip" aria-expanded="false" aria-controls="${esc(s.id)}" aria-label="Explain ${esc(s.label)}">?</button>
          </span>
          <strong class="mono">${s.val !== null ? `${s.val}/100` : "—"}</strong>
        </div>
        <div class="subscore-track" aria-hidden="true">
          <div class="subscore-fill" style="width:${s.val !== null ? Math.min(100, Math.max(0, s.val)) : 0}%;background:${p._tier.fill};"></div>
        </div>
        <div class="subscore-tip-box" id="${esc(s.id)}" hidden>${esc(s.help)}</div>
      </div>
    `).join("");

    const detailsEl = el("dcSubscoresDetails");
    if (detailsEl && window.innerWidth < 640) detailsEl.removeAttribute("open");

    const auditNoteEl = el("dcAuditNote");
    const districtAudits = (CV_GT_GEOJSON.features || []).filter(
      (f) => f.properties && f.properties.district_name_en === p.district_name_en
    );
    if (districtAudits.length > 0) {
      const names = districtAudits.map((f) => f.properties.name_en || f.properties.name).join(" and ");
      auditNoteEl.innerHTML = `${evBadgeHtml("Measured", "ev-measured")} <strong>Field check recorded:</strong> Street View inspections confirmed flush/lowered paving on ${esc(names)}. Temporary obstructions can still occur.`;
      auditNoteEl.classList.remove("is-hidden");
    } else {
      auditNoteEl.classList.add("is-hidden");
    }
  }

  function selectDistrict(nameEn, opts = {}) {
    const { panMap = false, customLatLon = null, customZoom = 15, switchTab = true } = opts;
    const entry = districtFeatureMap[nameEn];
    if (!entry) return;
    selectedDistrictName = nameEn;
    const p = entry.feat.properties;
    renderDistrictConditions(p);
    setStatusPill(`${p.district_name_en} · WC ${p._displayScore ?? "—"} · Bike ${p._bikeDisplayScore ?? "—"} · Cov ${p._coverage.pct ?? "—"}%`);
    if (btnMapInspectJump && window.innerWidth < 1024) {
      btnMapInspectJump.textContent = `Inspect ${p.district_name_en} ↓`;
      btnMapInspectJump.classList.remove("is-hidden");
    }
    renderDistrictList();
    refreshAllDistrictStyles();
    if (switchTab) activateTab("area");
    if (panMap) {
      if (customLatLon) map.setView(customLatLon, customZoom, { animate: !prefersReducedMotion });
      else map.fitBounds(entry.layer.getBounds(), { maxZoom: 14, animate: !prefersReducedMotion });
    }
  }

  // Step 3: Reported Barriers Layer & List
  const obsStatusNote = document.getElementById("obsStatusNote");
  const obsVisibleList = document.getElementById("obsVisibleList");
  const obsListCount = document.getElementById("obsListCount");
  const obsSourceSelect = document.getElementById("obsSourceSelect");
  const mapBarrierCount = document.getElementById("mapBarrierCount");
  const tabBarriersCount = document.getElementById("tabBarriersCount");

  function setBarrierCountBadges(count) {
    if (mapBarrierCount) mapBarrierCount.textContent = String(count);
    if (tabBarriersCount) tabBarriersCount.textContent = String(count);
  }

  function formatObstacleCategory(cat) {
    const mapCat = {
      vendor_encroachment: "Vendors",
      parked_vehicle_on_sidewalk: "Parked vehicles",
      damaged_or_uneven_pavement: "Broken pavement",
      utility_or_infrastructure_obstruction: "Utility poles",
      missing_or_blocked_curb_ramp: "Curb ramp",
      flooding_or_drainage_hazard: "Flooding",
      crossing_or_footbridge_hazard: "Crossing / bridge",
      bike_lane_obstruction: "Bike lane block",
      unramped_stairs: "Un-ramped stairs",
      narrow_width: "Narrow (<1.5 m)",
      narrow_sidewalk: "Narrow (<1.5 m)"
    };
    return mapCat[String(cat || "").toLowerCase()] || String(cat || "Barrier").replace(/_/g, " ");
  }

  function matchesCategory(itemCat, filterCat) {
    if (!filterCat || filterCat === "all") return true;
    const c = String(itemCat || "").toLowerCase();
    const f = String(filterCat || "").toLowerCase();
    if (f === "narrow_width" || f === "narrow_sidewalk") {
      return c === "narrow_width" || c === "narrow_sidewalk";
    }
    return c === f;
  }

  function renderObstacleMarkersAndList(items) {
    obstaclesLayerGroup.clearLayers();
    obstacleMarkerMap.clear();
    const valid = [];

    (items || []).forEach((ob) => {
      const lat = numOrNull(ob.lat);
      const lon = numOrNull(ob.lon);
      if (lat === null || lon === null) return;
      const src = String(ob.source || "traffy").toLowerCase();
      const isOpen = ob.is_open !== false;
      const fill = src === "cv" ? "#7c3aed" : (src === "osm" ? "#dc2626" : (isOpen ? "#d97706" : "#64748b"));
      const srcClass = src === "cv" ? "obs-src-cv" : (src === "osm" ? "obs-src-osm" : "obs-src-traffy");
      const srcLabel = src === "cv" ? "Reported · CV" : (src === "osm" ? "Measured · OSM" : "Reported · Traffy");
      const stateBadge = src === "traffy"
        ? `<span class="obs-state-badge ${isOpen ? "obs-state-open" : "obs-state-resolved"}">${isOpen ? "Open" : "Resolved"}</span>`
        : (src === "osm" ? `<span class="obs-state-badge obs-state-open">Permanent</span>` : `<span class="obs-state-badge ${isOpen ? "obs-state-open" : "obs-state-resolved"}">${isOpen ? "Active" : "After-photo"}</span>`);
      const safePhoto = safeHttpsUrl(ob.photo_url);
      const metaParts = [];
      if (ob.district_name_en) metaParts.push(ob.district_name_en);
      if (ob.timestamp) metaParts.push(String(ob.timestamp).slice(0, 10));
      const photoHtml = safePhoto
        ? `<a class="obs-popup-link" href="${esc(safePhoto)}" target="_blank" rel="noopener noreferrer">View photo</a>`
        : "";
      const popupHtml = `
        <div class="obs-popup">
          <div class="obs-popup-head">
            <span class="obs-src-badge ${srcClass}">${esc(srcLabel)}</span>
            ${stateBadge}
          </div>
          <div class="obs-popup-cat">${esc(formatObstacleCategory(ob.category))}</div>
          ${metaParts.length ? `<div class="obs-popup-meta">${esc(metaParts.join(" · "))}</div>` : ""}
          ${ob.description ? `<p class="obs-popup-desc">${esc(ob.description)}</p>` : ""}
          ${photoHtml}
        </div>
      `;
      const marker = L.circleMarker([lat, lon], {
        radius: isCoarsePointer ? 8 : (src === "osm" ? 5 : 6),
        fillColor: fill,
        color: "#ffffff",
        weight: 1.5,
        opacity: 1,
        fillOpacity: isOpen ? 0.92 : 0.6
      }).bindPopup(popupHtml).addTo(obstaclesLayerGroup);

      const oid = String(ob.id || `${lat},${lon},${valid.length}`);
      obstacleMarkerMap.set(oid, marker);
      valid.push({ ob, oid, srcClass, srcLabel, stateBadge, metaParts, safePhoto });
    });

    setBarrierCountBadges(valid.length);
    if (obsListCount) obsListCount.textContent = `${valid.length} in view`;
    if (!obsVisibleList) return;

    if (valid.length === 0) {
      obsVisibleList.innerHTML = `<div class="d-empty">No matching barriers in the current map view. Try zooming out or changing filters.</div>`;
      return;
    }

    obsVisibleList.innerHTML = valid.slice(0, 15).map((entry) => `
      <article class="obs-card">
        <div class="obs-card-head">
          <span class="obs-src-badge ${entry.srcClass}">${esc(entry.srcLabel)}</span>
          ${entry.stateBadge}
          <span class="obs-card-cat">${esc(formatObstacleCategory(entry.ob.category))}</span>
        </div>
        ${entry.metaParts.length ? `<div class="obs-card-meta">${esc(entry.metaParts.join(" · "))}</div>` : ""}
        ${entry.ob.description ? `<p class="obs-card-desc">${esc(entry.ob.description)}</p>` : ""}
        <div class="obs-card-actions">
          <button type="button" class="obs-link-btn" data-focus-obs="${esc(entry.oid)}" data-lat="${esc(entry.ob.lat)}" data-lon="${esc(entry.ob.lon)}">Show on map</button>
          ${entry.safePhoto ? `<a class="obs-link-btn" href="${esc(entry.safePhoto)}" target="_blank" rel="noopener noreferrer">View photo</a>` : ""}
        </div>
      </article>
    `).join("");
  }

  obsVisibleList?.addEventListener("click", (e) => {
    const btn = e.target.closest("[data-focus-obs]");
    if (!btn) return;
    const lat = numOrNull(btn.dataset.lat);
    const lon = numOrNull(btn.dataset.lon);
    const marker = obstacleMarkerMap.get(btn.dataset.focusObs);
    if (lat !== null && lon !== null) {
      map.setView([lat, lon], Math.max(map.getZoom(), 16), { animate: !prefersReducedMotion });
      if (marker) marker.openPopup();
      if (window.innerWidth < 1024) scrollToElement(document.getElementById("mapShell"), "center");
    }
  });

  function loadObstaclesSummaryFallback() {
    const apply = () => {
      const summary = window.__OBSTACLES_SUMMARY;
      if (!summary || !Array.isArray(summary.obstacles)) {
        renderObstacleMarkersAndList([]);
        if (obsStatusNote) obsStatusNote.textContent = "Cached barrier sample unavailable.";
        return;
      }
      const b = map.getBounds();
      const filtered = summary.obstacles.filter((ob) => {
        if (!b.contains([ob.lat, ob.lon])) return false;
        if (obsOpenOnly && ob.is_open === false) return false;
        if (obsSourceFilter !== "all" && String(ob.source || "").toLowerCase() !== obsSourceFilter) return false;
        if (!matchesCategory(ob.category, obsCategoryFilter)) return false;
        return true;
      });
      renderObstacleMarkersAndList(filtered);
      if (obsStatusNote) {
        const totalAll = numOrNull(SAFE_OBSTACLES_META?.source_counts?.total);
        obsStatusNote.textContent = totalAll !== null
          ? `Showing ${filtered.length} sample barrier(s) in view (run local server for all ${fmtInt(totalAll)} records).`
          : `Showing ${filtered.length} sample barrier(s) in view.`;
      }
    };
    if (obsSummaryLoaded || window.__OBSTACLES_SUMMARY) {
      apply();
      return;
    }
    const s = document.createElement("script");
    s.src = "data/obstacles_summary.js";
    s.onload = () => { obsSummaryLoaded = true; apply(); };
    s.onerror = () => { obsSummaryLoaded = true; apply(); };
    document.head.appendChild(s);
  }

  async function refreshObstaclesInView() {
    if (!pillReportedBarriers?.classList.contains("active")) return;
    if (!liveApiReady) {
      loadObstaclesSummaryFallback();
      return;
    }
    if (obsFetchController) obsFetchController.abort();
    obsFetchController = new AbortController();
    const b = map.getBounds();
    const bbox = `${b.getSouth().toFixed(5)},${b.getWest().toFixed(5)},${b.getNorth().toFixed(5)},${b.getEast().toFixed(5)}`;
    const url = `/api/obstacles?bbox=${bbox}&source=${encodeURIComponent(obsSourceFilter)}&category=${encodeURIComponent(obsCategoryFilter)}&open_only=${obsOpenOnly ? "1" : "0"}&limit=400`;
    try {
      const resp = await fetch(url, { signal: obsFetchController.signal });
      if (!resp.ok) throw new Error("obstacle fetch failed");
      const data = await resp.json();
      renderObstacleMarkersAndList(data.obstacles || []);
      if (obsStatusNote) {
        const sc = data.source_counts || {};
        obsStatusNote.textContent = `${data.count} barrier(s) in view · Traffy: ${sc.traffy || 0}, CV: ${sc.cv || 0}, OSM: ${sc.osm || 0}.`;
      }
    } catch (err) {
      if (err.name === "AbortError") return;
      loadObstaclesSummaryFallback();
    }
  }

  function scheduleObstaclesRefresh() {
    if (!pillReportedBarriers?.classList.contains("active")) return;
    if (obsFetchTimer) clearTimeout(obsFetchTimer);
    obsFetchTimer = setTimeout(refreshObstaclesInView, 220);
  }

  function setObstaclesEnabled(on) {
    pillReportedBarriers?.classList.toggle("active", on);
    pillReportedBarriers?.setAttribute("aria-pressed", String(on));
    if (toggleObstaclesPanel) toggleObstaclesPanel.checked = on;
    if (on) {
      map.addLayer(obstaclesLayerGroup);
      refreshObstaclesInView();
    } else {
      map.removeLayer(obstaclesLayerGroup);
      obstaclesLayerGroup.clearLayers();
      obstacleMarkerMap.clear();
      setBarrierCountBadges(0);
      if (obsListCount) obsListCount.textContent = "Off";
      if (obsVisibleList) obsVisibleList.innerHTML = `<div class="d-empty">Turn on <strong>Show reported barriers on map</strong> above to inspect citizen reports and photo detections.</div>`;
    }
    updateLegendVisibility();
  }

  pillReportedBarriers?.addEventListener("click", () => {
    const willTurnOn = !pillReportedBarriers.classList.contains("active");
    setObstaclesEnabled(willTurnOn);
    if (willTurnOn && window.innerWidth >= 1024) activateTab("barriers");
  });
  toggleObstaclesPanel?.addEventListener("change", () => setObstaclesEnabled(toggleObstaclesPanel.checked));

  document.querySelectorAll(".seg-btn[data-obs-open]").forEach((btn) => {
    btn.addEventListener("click", () => {
      obsOpenOnly = btn.dataset.obsOpen === "1";
      document.querySelectorAll(".seg-btn[data-obs-open]").forEach((b) => {
        const active = b === btn;
        b.classList.toggle("active", active);
        b.setAttribute("aria-pressed", String(active));
      });
      if (!pillReportedBarriers?.classList.contains("active")) setObstaclesEnabled(true);
      else scheduleObstaclesRefresh();
    });
  });

  obsSourceSelect?.addEventListener("change", () => {
    obsSourceFilter = obsSourceSelect.value || "all";
    if (!pillReportedBarriers?.classList.contains("active")) setObstaclesEnabled(true);
    else scheduleObstaclesRefresh();
  });

  document.getElementById("obsCategoryChips")?.addEventListener("click", (e) => {
    const chip = e.target.closest(".filter-chip[data-obs-cat]");
    if (!chip) return;
    obsCategoryFilter = chip.dataset.obsCat || "all";
    document.querySelectorAll("#obsCategoryChips .filter-chip").forEach((btn) => {
      const active = btn === chip;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-pressed", String(active));
    });
    if (!pillReportedBarriers?.classList.contains("active")) setObstaclesEnabled(true);
    else scheduleObstaclesRefresh();
  });
  map.on("moveend", scheduleObstaclesRefresh);

  if (obsVisibleList) {
    obsVisibleList.innerHTML = `<div class="d-empty">Turn on <strong>Show reported barriers on map</strong> above to inspect citizen reports and photo detections.</div>`;
  }

  // Step 4: Advisory 3-Mode Path Comparison
  const navOriginInput = document.getElementById("navOriginInput");
  const navDestInput = document.getElementById("navDestInput");
  const navOriginSuggest = document.getElementById("navOriginSuggest");
  const navDestSuggest = document.getElementById("navDestSuggest");
  const navFeedback = document.getElementById("navFeedback");
  const navResultsWrap = document.getElementById("navResultsWrap");
  const navCompareGrid = document.getElementById("navCompareGrid");
  const navDirectionsDetails = document.getElementById("navDirectionsDetails");
  const navDirectionsBody = document.getElementById("navDirectionsBody");
  const navEngineNote = document.getElementById("navEngineNote");
  const toggleAvoidObstacles = document.getElementById("toggleAvoidObstacles");
  const mapPickBanner = document.getElementById("mapPickBanner");
  const mapPickText = document.getElementById("mapPickText");
  const btnClearActiveRoute = document.getElementById("btnClearActiveRoute");

  function setNavFeedback(text, isError = false) {
    if (!navFeedback) return;
    if (!text) {
      navFeedback.classList.add("is-hidden");
      navFeedback.classList.remove("is-error");
      navFeedback.textContent = "";
      return;
    }
    navFeedback.classList.remove("is-hidden");
    navFeedback.classList.toggle("is-error", isError);
    navFeedback.textContent = text;
  }

  function setPickMode(mode) {
    pickMode = mode;
    if (!mapPickBanner) return;
    if (!mode) {
      mapPickBanner.classList.add("is-hidden");
      return;
    }
    mapPickBanner.classList.remove("is-hidden");
    if (mapPickText) mapPickText.textContent = mode === "origin" ? "Tap the map to place Origin (A)." : "Tap the map to place Destination (B).";
    scrollToElement(document.getElementById("mapShell"), "center");
  }
  document.getElementById("btnCancelPick")?.addEventListener("click", () => setPickMode(null));

  function setRouteLegendVisible(show, hasBike = false) {
    ["route-foot", "route-wc"].forEach((k) => {
      const el = document.querySelector(`.legend-item[data-leg="${k}"]`);
      if (el) el.classList.toggle("is-hidden", !show);
    });
    const bikeLeg = document.querySelector('.legend-item[data-leg="route-bike"]');
    if (bikeLeg) bikeLeg.classList.toggle("is-hidden", !(show && hasBike));
    btnClearActiveRoute?.classList.toggle("is-hidden", !show);
  }

  function drawEndpoints() {
    activeRouteLayerGroup.eachLayer((layer) => {
      if (layer.options && layer.options._isEndpoint) activeRouteLayerGroup.removeLayer(layer);
    });
    if (navOrigin) {
      L.circleMarker([navOrigin.lat, navOrigin.lon], {
        radius: 7, color: "#ffffff", weight: 2, fillColor: "#0369a1", fillOpacity: 1, _isEndpoint: true
      }).bindTooltip(`<strong>Origin (A)</strong><div class="tip-sub">${esc(navOrigin.label)}</div>`, { className: "bkk-tooltip" }).addTo(activeRouteLayerGroup);
    }
    if (navDest) {
      L.circleMarker([navDest.lat, navDest.lon], {
        radius: 7, color: "#ffffff", weight: 2, fillColor: "#be123c", fillOpacity: 1, _isEndpoint: true
      }).bindTooltip(`<strong>Destination (B)</strong><div class="tip-sub">${esc(navDest.label)}</div>`, { className: "bkk-tooltip" }).addTo(activeRouteLayerGroup);
    }
  }

  function clearActivePath() {
    activeRouteLayerGroup.clearLayers();
    navResultsWrap?.classList.add("is-hidden");
    setRouteLegendVisible(false, false);
    document.querySelectorAll(".trip-card, .preset-chip").forEach((c) => c.classList.remove("active"));
    setNavFeedback("");
  }
  btnClearActiveRoute?.addEventListener("click", clearActivePath);

  function renderPathDecisionSummary(r, titleText) {
    if (!r || !navResultsWrap) return;
    const amb = r.ambulatory;
    const wc = r.wheelchair;
    const bike = r.bicycle;
    const wcReachable = Boolean(r.reachable_wheelchair && wc);
    const bikeReachable = Boolean(r.reachable_bicycle && bike);
    const stairs = numOrNull(amb?.stairs_traversed) || 0;
    const avoided = numOrNull(r.stairs_avoided) || 0;

    document.getElementById("decisionTitle").textContent = titleText || "Path comparison";
    const badge = document.getElementById("decisionBadge");
    if (!wcReachable) {
      badge.className = "trip-impact-badge impact-blocked";
      badge.textContent = "No mapped stair-free path";
    } else if (r.detour_ratio && r.detour_ratio > 1.005) {
      const ratioStr = r.detour_ratio >= 10 ? `${Math.round(r.detour_ratio)}x longer` : `${r.detour_ratio.toFixed(1)}x longer`;
      badge.className = "trip-impact-badge impact-detour";
      badge.textContent = `WC detour · ${ratioStr}`;
    } else {
      badge.className = "trip-impact-badge impact-stepfree";
      badge.textContent = "Stair-free estimate";
    }

    const wcNote = wcReachable
      ? [formatDuration(wc.estimated_duration_min), avoided > 0 ? `avoids ${avoided} stair${avoided === 1 ? "" : "s"}` : "0 stairs"].filter(Boolean).join(" · ")
      : "Disconnected by stairs/barriers";
    const ambNote = amb
      ? [formatDuration(amb.estimated_duration_min), stairs === 0 ? "0 stairs" : `${stairs} stair${stairs === 1 ? "" : "s"}`].filter(Boolean).join(" · ")
      : "Unavailable";
    const bikeNote = bikeReachable
      ? [formatDuration(bike.estimated_duration_min), numOrNull(bike.bicycle_shared_m) > 0 ? `${formatMeters(bike.bicycle_shared_m)} bike/shared` : "bike/road network"].filter(Boolean).join(" · ")
      : "Unavailable";

    navCompareGrid.innerHTML = `
      <div class="decision-mode-card ${wcReachable ? "is-wc" : "is-blocked"}">
        <span class="decision-mode-label">Wheelchair</span>
        <span class="decision-mode-dist mono">${esc(wcReachable ? formatMeters(wc.distance_m) : "Blocked")}</span>
        <span class="decision-mode-note">${esc(wcNote)}</span>
      </div>
      <div class="decision-mode-card is-walk">
        <span class="decision-mode-label">Walking</span>
        <span class="decision-mode-dist mono">${esc(amb ? formatMeters(amb.distance_m) : "N/A")}</span>
        <span class="decision-mode-note">${esc(ambNote)}</span>
      </div>
      <div class="decision-mode-card is-bike">
        <span class="decision-mode-label">Cycling</span>
        <span class="decision-mode-dist mono">${esc(bikeReachable ? formatMeters(bike.distance_m) : "N/A")}</span>
        <span class="decision-mode-note">${esc(bikeNote)}</span>
      </div>
    `;

    // Path Evidence Composition Bar — strictly from actual edge class lengths (ZERO subtraction)
    const evBox = document.getElementById("pathEvidenceBox");
    if (wcReachable && numOrNull(wc.distance_m) > 0) {
      const dist = Number(wc.distance_m);
      const verM = numOrNull(wc.verified_wheelchair_m) || 0;
      const swM = numOrNull(wc.road_with_sidewalk_m) || 0;
      const bkM = numOrNull(wc.bicycle_shared_m) || 0;
      const roadM = numOrNull(wc.roadway_connector_m) || 0;
      const unvM = numOrNull(wc.walkable_unverified_m) || 0;
      const pctOf = (m) => (m / dist) * 100;

      document.getElementById("pathEvidencePctLabel").textContent = `${Math.round(pctOf(verM))}% verified WC`;
      document.getElementById("pathEvidenceBar").innerHTML = `
        <div class="stacked-seg-verified" style="width:${pctOf(verM).toFixed(2)}%"></div>
        <div class="stacked-seg-sidewalk" style="width:${pctOf(swM).toFixed(2)}%"></div>
        <div class="stacked-seg-bike" style="width:${pctOf(bkM).toFixed(2)}%"></div>
        <div class="stacked-seg-unverified" style="width:${pctOf(unvM).toFixed(2)}%"></div>
        <div class="stacked-seg-road" style="width:${pctOf(roadM).toFixed(2)}%"></div>
      `;
      const obsCount = numOrNull(wc.obstacle_exposure_count) || 0;
      const obsAvoided = numOrNull(r.obstacles_avoided_count) || 0;
      const rows = [
        `<li><span>${evBadgeHtml("Meas/Inf", "ev-measured")} Verified WC</span><strong class="mono">${pctOf(verM).toFixed(1)}% · ${esc(formatMeters(verM))}</strong></li>`
      ];
      if (swM > 0) rows.push(`<li><span>${evBadgeHtml("Inferred", "ev-inferred")} Road w/ sidewalk</span><strong class="mono">${pctOf(swM).toFixed(1)}% · ${esc(formatMeters(swM))}</strong></li>`);
      if (bkM > 0) rows.push(`<li><span>${evBadgeHtml("Isolated", "ev-inferred")} Bike / shared path</span><strong class="mono">${pctOf(bkM).toFixed(1)}% · ${esc(formatMeters(bkM))}</strong></li>`);
      rows.push(`<li><span>${evBadgeHtml("Unknown", "ev-unknown")} Walkable unverified</span><strong class="mono">${pctOf(unvM).toFixed(1)}% · ${esc(formatMeters(unvM))}</strong></li>`);
      if (roadM > 0) rows.push(`<li><span>${evBadgeHtml("Inferred", "ev-reported")} Roadway connector</span><strong class="mono">${pctOf(roadM).toFixed(1)}% · ${esc(formatMeters(roadM))}</strong></li>`);
      if (obsCount > 0 || obsAvoided > 0) {
        rows.push(`<li><span>${evBadgeHtml("Reported", "ev-reported")} Reported barriers</span><strong class="mono">${obsCount}${obsAvoided > 0 ? ` (${obsAvoided} avoided)` : ""}</strong></li>`);
      }
      document.getElementById("pathEvidenceList").innerHTML = rows.join("");
      evBox.hidden = false;
    } else {
      evBox.hidden = true;
    }

    const warnEl = document.getElementById("decisionWarnings");
    const warnings = Array.isArray(wc?.warnings) ? [...wc.warnings] : [];
    if (!wcReachable) warnings.unshift("Un-ramped stairs or barriers disconnect this pair in the mapped wheelchair network.");
    if (wcReachable && (numOrNull(wc.verified_wheelchair_m) || 0) / Math.max(1, Number(wc.distance_m)) < 0.25) {
      warnings.push("Most of this wheelchair estimate uses unverified footpaths — confirm curb ramps and clear width locally.");
    }
    if (warnings.length > 0) {
      warnEl.innerHTML = warnings.map((w) => `<li>${esc(w)}</li>`).join("");
      warnEl.classList.remove("is-hidden");
    } else {
      warnEl.classList.add("is-hidden");
    }

    if (wc && Array.isArray(wc.turn_by_turn) && wc.turn_by_turn.length > 0) {
      navDirectionsBody.innerHTML = `
        <h4 class="nav-dir-group-title">Wheelchair stair-avoiding segments</h4>
        <ol class="nav-dir-list">
          ${wc.turn_by_turn.map((s) => `
            <li>
              <span>${esc(s.instruction)}</span>
              <span class="mono"> (${esc(formatMeters(s.distance_m))})</span>
              ${s.warning ? `<span class="nav-dir-step-warn">${esc(s.warning)}</span>` : ""}
            </li>
          `).join("")}
        </ol>
      `;
      navDirectionsDetails.classList.remove("is-hidden");
    } else {
      navDirectionsDetails.classList.add("is-hidden");
    }

    navResultsWrap.classList.remove("is-hidden");
  }

  function plotPathOnMap(r, titleText) {
    activeRouteLayerGroup.clearLayers();
    const boundsPts = [];

    if (r.ambulatory?.coords_segments) {
      const ambHtml = `<div class="popup-ev-row">${evBadgeHtml("Walking", "ev-unknown")}<span class="popup-title">Shortest walk</span></div><div class="tip-sub">${esc(formatMeters(r.ambulatory.distance_m))} · ${esc(r.ambulatory.stairs_traversed || 0)} stair(s)</div>`;
      r.ambulatory.coords_segments.forEach((seg) => {
        const pl = L.polyline(seg, { color: "#334155", weight: 3.5, dashArray: "7 5", opacity: 0.9 })
          .bindTooltip(ambHtml, { className: "bkk-tooltip" })
          .bindPopup(ambHtml)
          .addTo(activeRouteLayerGroup);
        seg.forEach((pt) => boundsPts.push(pt));
      });
    }
    const hasBikeSegs = Boolean(r.bicycle?.coords_segments?.length);
    if (hasBikeSegs) {
      const bkHtml = `<div class="popup-ev-row">${evBadgeHtml("Cycling", "ev-reported")}<span class="popup-title">Cycling route</span></div><div class="tip-sub">${esc(formatMeters(r.bicycle.distance_m))} · Separate bike/road network</div>`;
      r.bicycle.coords_segments.forEach((seg) => {
        const pl = L.polyline(seg, { color: "#ea580c", weight: 3.0, dashArray: "4 6", opacity: 0.85 }).addTo(activeRouteLayerGroup);
        bindTouchFriendlyInfo(pl, bkHtml);
        seg.forEach((pt) => boundsPts.push(pt));
      });
    }
    if (r.wheelchair?.coords_segments) {
      const wcHtml = `<div class="popup-ev-row">${evBadgeHtml("Wheelchair", "ev-measured")}<span class="popup-title">Stair-avoiding estimate</span></div><div class="tip-sub">${esc(formatMeters(r.wheelchair.distance_m))} · Advisory only</div>`;
      r.wheelchair.coords_segments.forEach((seg) => {
        L.polyline(seg, { color: "#ffffff", weight: 7.5, opacity: 0.95 }).addTo(activeRouteLayerGroup);
        const pl = L.polyline(seg, { color: "#059669", weight: 4.5, opacity: 0.98 })
          .bindTooltip(wcHtml, { className: "bkk-tooltip" })
          .bindPopup(wcHtml)
          .addTo(activeRouteLayerGroup);
        seg.forEach((pt) => boundsPts.push(pt));
      });
    }

    if (r.origin_latlon) {
      L.circleMarker(r.origin_latlon, { radius: 7, color: "#ffffff", weight: 2, fillColor: "#0369a1", fillOpacity: 1, _isEndpoint: true })
        .bindTooltip("<strong>Origin (A)</strong>", { className: "bkk-tooltip" }).addTo(activeRouteLayerGroup);
      boundsPts.push(r.origin_latlon);
    }
    if (r.dest_latlon) {
      L.circleMarker(r.dest_latlon, { radius: 7, color: "#ffffff", weight: 2, fillColor: "#be123c", fillOpacity: 1, _isEndpoint: true })
        .bindTooltip("<strong>Destination (B)</strong>", { className: "bkk-tooltip" }).addTo(activeRouteLayerGroup);
      boundsPts.push(r.dest_latlon);
    }

    if (boundsPts.length > 0) {
      map.fitBounds(L.latLngBounds(boundsPts), { padding: [44, 44], maxZoom: 17, animate: !prefersReducedMotion });
    }
    setRouteLegendVisible(true, hasBikeSegs);
    setStatusPill(`Path: ${titleText}`);
  }

  function showPrecomputedTrip(routeObj) {
    const meta = TRIP_STORY_META[routeObj.od_id] || { title: routeObj.name };
    plotPathOnMap(routeObj, meta.title);
    renderPathDecisionSummary(routeObj, meta.title);
    document.querySelectorAll(".trip-card, .preset-chip").forEach((c) => {
      c.classList.toggle("active", c.dataset.odId === routeObj.od_id);
    });
    activateTab("plan");
    scrollToElement(document.getElementById("explorer"), "start");
  }

  // Render OD Preset Chips inside Step 4 & 3-Mode Crossing Cards below
  (() => {
    const ordered = [...(OD_ROUTES || [])].sort((a, b) => {
      const ia = TRIP_ORDER.indexOf(a.od_id);
      const ib = TRIP_ORDER.indexOf(b.od_id);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });

    const presetWrap = document.getElementById("odPresetChips");
    if (presetWrap) {
      presetWrap.innerHTML = ordered.map((r) => {
        const meta = TRIP_STORY_META[r.od_id] || { short: r.od_id };
        return `<button type="button" class="preset-chip" data-od-id="${esc(r.od_id)}">${esc(meta.short)}</button>`;
      }).join("");
      presetWrap.addEventListener("click", (e) => {
        const chip = e.target.closest(".preset-chip[data-od-id]");
        if (!chip) return;
        const found = ordered.find((x) => x.od_id === chip.dataset.odId);
        if (found) showPrecomputedTrip(found);
      });
    }

    const grid = document.getElementById("tripsGrid");
    if (grid) {
      grid.innerHTML = ordered.map((r) => {
        const meta = TRIP_STORY_META[r.od_id] || { title: r.name || r.od_id, context: "" };
        const amb = r.ambulatory;
        const wc = r.wheelchair;
        const bike = r.bicycle;
        const wcReachable = Boolean(r.reachable_wheelchair && wc);
        const bikeReachable = Boolean(r.reachable_bicycle && bike);
        const stairs = numOrNull(amb?.stairs_traversed) || 0;
        const avoided = numOrNull(r.stairs_avoided) || 0;

        let badgeHtml = `<span class="trip-impact-badge impact-stepfree">Stair-free</span>`;
        if (!wcReachable) badgeHtml = `<span class="trip-impact-badge impact-blocked">No mapped stair-free path</span>`;
        else if (r.detour_ratio && r.detour_ratio > 1.005) {
          const label = r.detour_ratio >= 10 ? `${Math.round(r.detour_ratio)}x longer` : `${r.detour_ratio.toFixed(1)}x longer`;
          badgeHtml = `<span class="trip-impact-badge impact-detour">WC ${esc(label)} (+${esc(formatMeters(r.detour_extra_m || 0))})</span>`;
        }

        return `
          <article class="trip-card" data-od-id="${esc(r.od_id)}">
            <div>
              <div class="trip-card-head">
                <h3 class="trip-title">${esc(meta.title)}</h3>
                ${badgeHtml}
              </div>
              <div class="trip-compare trip-compare-3" style="margin-top:10px;">
                <div class="trip-mode-box">
                  <span class="trip-mode-label">Walking</span>
                  <span class="trip-mode-val mono">${esc(amb ? formatMeters(amb.distance_m) : "N/A")}</span>
                  <span class="trip-mode-note">${stairs === 0 ? "0 stairways" : `${stairs} stairway${stairs === 1 ? "" : "s"}`}</span>
                </div>
                <div class="trip-mode-box">
                  <span class="trip-mode-label">Wheelchair</span>
                  <span class="trip-mode-val mono ${wcReachable ? "is-wc" : "is-blocked"}">${esc(wcReachable ? formatMeters(wc.distance_m) : "Blocked")}</span>
                  <span class="trip-mode-note">${wcReachable ? (avoided > 0 ? `Avoids ${avoided} stair${avoided === 1 ? "" : "s"}` : "0 stairs") : "Disconnected"}</span>
                </div>
                <div class="trip-mode-box">
                  <span class="trip-mode-label">Cycling</span>
                  <span class="trip-mode-val mono">${esc(bikeReachable ? formatMeters(bike.distance_m) : "N/A")}</span>
                  <span class="trip-mode-note">${bikeReachable ? (numOrNull(bike.bicycle_shared_m) > 0 ? `${formatMeters(bike.bicycle_shared_m)} shared` : "Bike/road") : "Disconnected"}</span>
                </div>
              </div>
            </div>
            <div class="trip-footer">
              <p class="trip-context">${esc(meta.context)}</p>
              <button type="button" class="btn-secondary btn-sm btn-show-trip" data-od-id="${esc(r.od_id)}">Inspect on map</button>
            </div>
          </article>
        `;
      }).join("");

      grid.addEventListener("click", (e) => {
        const btn = e.target.closest(".btn-show-trip[data-od-id]");
        if (!btn) return;
        const found = ordered.find((x) => x.od_id === btn.dataset.odId);
        if (found) showPrecomputedTrip(found);
      });
    }
  })();

  // Autocomplete & Custom A->B Path Check
  function buildOfflinePlaceMatches(query) {
    const q = String(query || "").trim().toLowerCase();
    const out = [];
    Object.entries(DISTRICT_HUBS_INDEX).forEach(([distName, info]) => {
      if (!info.focusLatLon) return;
      const hay = `${distName} ${info.label} ${(info.keywords || []).join(" ")}`.toLowerCase();
      if (!q || hay.includes(q)) {
        out.push({ name: info.label.split("·")[0].trim(), name_th: "", kind: "area", district: distName, lat: info.focusLatLon[0], lon: info.focusLatLon[1] });
      }
    });
    if (q) {
      getSortedByActiveLens().forEach((f) => {
        const p = f.properties;
        if (`${p.district_name_en || ""} ${p.name || ""}`.toLowerCase().includes(q)) {
          const b = districtFeatureMap[p.district_name_en]?.layer?.getBounds();
          if (b) {
            const c = b.getCenter();
            out.push({ name: p.district_name_en, name_th: p.name || "", kind: "district", district: p.district_name_en, lat: Number(c.lat.toFixed(6)), lon: Number(c.lng.toFixed(6)) });
          }
        }
      });
    }
    return out.slice(0, 8);
  }

  function setupAutocomplete(inputEl, suggestEl, slot) {
    let timer = null;
    let activeIdx = -1;

    function getOptionEls() {
      return suggestEl ? Array.from(suggestEl.querySelectorAll(".nav-suggest-item[role='option']")) : [];
    }

    function setExpanded(isOpen) {
      if (suggestEl) suggestEl.hidden = !isOpen;
      if (inputEl) inputEl.setAttribute("aria-expanded", String(isOpen));
      if (!isOpen) {
        activeIdx = -1;
        inputEl?.removeAttribute("aria-activedescendant");
      }
    }

    function setActiveOption(idx) {
      const opts = getOptionEls();
      if (opts.length === 0) {
        activeIdx = -1;
        inputEl?.removeAttribute("aria-activedescendant");
        return;
      }
      activeIdx = ((idx % opts.length) + opts.length) % opts.length;
      opts.forEach((opt, i) => {
        const selected = i === activeIdx;
        opt.classList.toggle("is-active", selected);
        opt.setAttribute("aria-selected", String(selected));
      });
      const current = opts[activeIdx];
      if (current.id) inputEl?.setAttribute("aria-activedescendant", current.id);
      current.scrollIntoView({ block: "nearest" });
    }

    function selectOption(btn) {
      if (!btn) return;
      const point = { lat: Number(btn.dataset.lat), lon: Number(btn.dataset.lon), label: btn.dataset.label || "Selected point" };
      if (slot === "origin") { navOrigin = point; if (navOriginInput) navOriginInput.value = point.label; }
      else { navDest = point; if (navDestInput) navDestInput.value = point.label; }
      setExpanded(false);
      drawEndpoints();
    }

    inputEl?.addEventListener("input", () => {
      if (timer) clearTimeout(timer);
      const q = inputEl.value.trim();
      if (slot === "origin") navOrigin = null; else navDest = null;
      if (q.length < 2) { setExpanded(false); return; }
      timer = setTimeout(async () => {
        let items = [];
        if (liveApiReady) {
          try {
            const resp = await fetch(`/api/geocode?q=${encodeURIComponent(q)}&limit=8`);
            if (resp.ok) items = (await resp.json()).results || [];
          } catch (_) {
            items = [];
          }
        }
        if (items.length === 0) items = buildOfflinePlaceMatches(q);
        if (items.length === 0) { setExpanded(false); return; }
        suggestEl.innerHTML = items.map((item, idx) => `
          <button type="button" id="${esc(suggestEl.id)}-opt-${idx}" class="nav-suggest-item" role="option" aria-selected="false" data-lat="${esc(item.lat)}" data-lon="${esc(item.lon)}" data-label="${esc(item.name)}">
            <span class="nav-suggest-name">${esc(item.name)} ${item.name_th ? `<span lang="th" class="rank-thai">${esc(item.name_th)}</span>` : ""}</span>
            <span class="nav-suggest-meta">${esc(item.kind || "place")}${item.district ? ` · ${esc(item.district)}` : ""}</span>
          </button>
        `).join("");
        activeIdx = -1;
        setExpanded(true);
      }, 180);
    });

    inputEl?.addEventListener("keydown", (e) => {
      const isOpen = suggestEl && !suggestEl.hidden;
      const opts = getOptionEls();
      if (e.key === "ArrowDown") {
        if (!isOpen || opts.length === 0) return;
        e.preventDefault();
        setActiveOption(activeIdx < 0 ? 0 : activeIdx + 1);
      } else if (e.key === "ArrowUp") {
        if (!isOpen || opts.length === 0) return;
        e.preventDefault();
        setActiveOption(activeIdx < 0 ? opts.length - 1 : activeIdx - 1);
      } else if (e.key === "Enter") {
        if (!isOpen || opts.length === 0) return;
        e.preventDefault();
        selectOption(opts[activeIdx >= 0 ? activeIdx : 0]);
      } else if (e.key === "Escape") {
        if (!isOpen) return;
        e.preventDefault();
        e.stopPropagation();
        setExpanded(false);
      }
    });

    suggestEl?.addEventListener("click", (e) => {
      selectOption(e.target.closest(".nav-suggest-item"));
    });
  }
  setupAutocomplete(navOriginInput, navOriginSuggest, "origin");
  setupAutocomplete(navDestInput, navDestSuggest, "dest");

  document.addEventListener("click", (e) => {
    if (!e.target.closest(".nav-autocomplete-wrap")) {
      if (navOriginSuggest) { navOriginSuggest.hidden = true; navOriginInput?.setAttribute("aria-expanded", "false"); navOriginInput?.removeAttribute("aria-activedescendant"); }
      if (navDestSuggest) { navDestSuggest.hidden = true; navDestInput?.setAttribute("aria-expanded", "false"); navDestInput?.removeAttribute("aria-activedescendant"); }
    }
  });

  async function executeCustomPathCheck() {
    if (!navOrigin || !navDest) {
      setNavFeedback("Choose both Origin (A) and Destination (B) via search or Tap map.", true);
      return;
    }
    if (!liveApiReady) {
      setNavFeedback("Custom A→B path checks run on the local server (python app/server.py --port 8080). Use the 7 example crossings above in static mode.");
      return;
    }
    const avoid = toggleAvoidObstacles?.checked ? "1" : "0";
    setNavFeedback("Comparing walking, wheelchair, and cycling estimates...");
    try {
      const url = `/api/route?orig=${navOrigin.lat},${navOrigin.lon}&dest=${navDest.lat},${navDest.lon}&mode=all&avoid_obstacles=${avoid}`;
      const resp = await fetch(url);
      const r = await resp.json();
      if (!resp.ok) throw new Error(r.error || "Could not check path");
      const title = `${navOrigin.label} → ${navDest.label}`;
      plotPathOnMap(r, title);
      renderPathDecisionSummary(r, title);
      setNavFeedback(r.obstacles_avoided_count > 0 ? `Rerouted around ${r.obstacles_avoided_count} reported barrier segment(s).` : "Advisory 3-mode comparison ready.");
    } catch (err) {
      setNavFeedback(`Could not compute path: ${err.message}`, true);
    }
  }

  function setPointFromMapCenter(slot) {
    const center = map.getCenter();
    const lat = Number(center.lat.toFixed(6));
    const lon = Number(center.lng.toFixed(6));
    const pt = { lat, lon, label: `Map center (${lat.toFixed(4)}, ${lon.toFixed(4)})` };
    setPickMode(null);
    if (slot === "origin") {
      navOrigin = pt;
      if (navOriginInput) navOriginInput.value = pt.label;
      drawEndpoints();
      setNavFeedback(navDest ? "Origin set to map center. Compare all 3 modes." : "Origin set to map center. Now select Destination (B).");
    } else {
      navDest = pt;
      if (navDestInput) navDestInput.value = pt.label;
      drawEndpoints();
      if (navOrigin && liveApiReady) executeCustomPathCheck();
      else setNavFeedback(navOrigin ? "Destination set to map center. Compare all 3 modes." : "Destination set to map center. Now select Origin (A).");
    }
  }

  document.getElementById("btnPickOrigin")?.addEventListener("click", () => setPickMode("origin"));
  document.getElementById("btnPickDest")?.addEventListener("click", () => setPickMode("dest"));
  document.getElementById("btnCenterOrigin")?.addEventListener("click", () => setPointFromMapCenter("origin"));
  document.getElementById("btnCenterDest")?.addEventListener("click", () => setPointFromMapCenter("dest"));
  document.getElementById("btnSwapRoute")?.addEventListener("click", () => {
    const tmp = navOrigin; navOrigin = navDest; navDest = tmp;
    if (navOriginInput) navOriginInput.value = navOrigin ? navOrigin.label : "";
    if (navDestInput) navDestInput.value = navDest ? navDest.label : "";
    drawEndpoints();
  });
  document.getElementById("btnComputeRoute")?.addEventListener("click", executeCustomPathCheck);
  document.getElementById("btnClearNavRoute")?.addEventListener("click", () => {
    navOrigin = null; navDest = null;
    if (navOriginInput) navOriginInput.value = "";
    if (navDestInput) navDestInput.value = "";
    setPickMode(null);
    clearActivePath();
  });
  toggleAvoidObstacles?.addEventListener("change", () => {
    if (navOrigin && navDest && liveApiReady) executeCustomPathCheck();
  });

  map.on("click", (ev) => {
    if (!pickMode) return;
    const lat = Number(ev.latlng.lat.toFixed(6));
    const lon = Number(ev.latlng.lng.toFixed(6));
    const pt = { lat, lon, label: `${lat.toFixed(4)}, ${lon.toFixed(4)}` };
    if (pickMode === "origin") {
      navOrigin = pt;
      if (navOriginInput) navOriginInput.value = pt.label;
      setPickMode(null);
      drawEndpoints();
      setNavFeedback(navDest ? "Origin set. Tap Compare all 3 modes." : "Origin set. Now select Destination (B).");
    } else if (pickMode === "dest") {
      navDest = pt;
      if (navDestInput) navDestInput.value = pt.label;
      setPickMode(null);
      drawEndpoints();
      if (navOrigin && liveApiReady) executeCustomPathCheck();
      else setNavFeedback("Destination set. Now select Origin (A).");
    }
  });

  // Escape key closes popovers, help boxes, and drawer
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (pickMode) { setPickMode(null); return; }
    if (layersPopover && !layersPopover.hidden) { setLayersOpen(false); btnLayers?.focus(); return; }
    const openTip = document.querySelector(".subscore-tip-box:not([hidden])");
    if (openTip) {
      openTip.hidden = true;
      const tipBtn = document.querySelector(`.btn-help-tip[aria-controls="${openTip.id}"]`);
      if (tipBtn) { tipBtn.setAttribute("aria-expanded", "false"); tipBtn.focus(); }
      return;
    }
    if (districtDrawer && !districtDrawer.hidden) { setDrawerOpen(false); btnToggleDistrictDrawer?.focus(); }
  });

  // Data Transparency Section Hydration (Zero Subtraction, Zero Hardcoded Fallbacks)
  (() => {
    const el = (id) => document.getElementById(id);

    // 1. Evidence Taxonomy 4-Card Metrics
    const wcTax = SAFE_EVAL.verified_wheelchair_evidence_taxonomy || {};
    const rawOsmW = numOrNull(POST_COV.raw_osm_width_measured_count);
    const gtW = numOrNull(POST_COV.field_audit_width_measured_count);
    const cvW = numOrNull(POST_COV.cv_width_measured_count);
    const unvKm = numOrNull(SAFE_EVAL.walkable_unverified_km);
    const totalFootKm = numOrNull(SAFE_EVAL.total_footway_length_km);
    const traffyTot = numOrNull(SAFE_TRAFFY_SUMMARY?.total_obstacles ?? SAFE_OBSTACLES_META?.source_counts?.traffy);
    const traffyOp = numOrNull(SAFE_TRAFFY_SUMMARY?.open_obstacles ?? SAFE_EVAL.total_open_traffy_unique);
    const mlRows = numOrNull(POST_COV.ml_enrichment_artifact_rows);

    if (el("evMeasuredMetric")) el("evMeasuredMetric").textContent = wcTax.measured_km !== undefined ? formatKm(wcTax.measured_km) : "—";
    if (el("evMeasuredDesc")) {
      el("evMeasuredDesc").textContent =
        `${fmtInt(wcTax.measured_segments)} verified WC segments from explicit OSM, ≥1.5 m width/smooth, field audits (${fmtInt(gtW)}), and unblocked CV. ` +
        `Raw OSM measured width: ${fmtInt(rawOsmW)} ways.`;
    }
    if (el("evInferredMetric")) el("evInferredMetric").textContent = wcTax.inferred_km !== undefined ? formatKm(wcTax.inferred_km) : "—";
    if (el("evInferredDesc")) {
      el("evInferredDesc").textContent =
        `${fmtInt(wcTax.inferred_segments)} verified WC segments from pedestrian/living streets and ≤300 m curb propagation. ` +
        (mlRows !== null ? `LightGBM ml_* predictions (${fmtInt(mlRows)} rows) stay strictly isolated.` : "ML predictions stay strictly isolated.");
    }
    if (el("evReportedMetric")) el("evReportedMetric").textContent = traffyTot !== null ? `${fmtInt(traffyTot)} tickets` : "—";
    if (el("evReportedDesc")) {
      el("evReportedDesc").textContent =
        `${fmtInt(traffyOp)} open Traffy reports, ${fmtInt(CV_RECON.sqlite_cv_active_open_count)} active CV obstacles, ` +
        `and ${fmtInt(cvW)} guarded CV width measurements (${fmtInt(POST_COV.cv_width_narrow_barrier_count)} <1.5 m).`;
    }
    if (el("evUnknownMetric")) el("evUnknownMetric").textContent = formatKm(unvKm);
    if (el("evUnknownDesc")) {
      el("evUnknownDesc").textContent =
        `${fmtInt(SAFE_EVAL.walkable_unverified_segments)} unverified paths (${fmtPct(CLASS_50?.walkable_unverified?.share_pct)}) plus raw OSM missingness ` +
        `(${fmtPct(RAW_MISS.footway_width_unknown_pct, 2)} width, ${fmtPct(RAW_MISS.crossing_kerb_unknown_pct, 2)} kerb).`;
    }

    // 2. Actual Mapped Path Classification Bars (NO subtraction)
    const evEl = el("evidenceBars");
    if (evEl && CLASS_50 && totalFootKm !== null && totalFootKm > 0) {
      const rows = [
        { key: "verified_wheelchair", label: "Verified wheelchair paths", badge: evBadgeHtml("Meas/Inf", "ev-measured"), color: "#059669" },
        { key: "walkable_unverified", label: "Walkable unverified (missing tags)", badge: evBadgeHtml("Unknown", "ev-unknown"), color: "#64748b" },
        { key: "inaccessible", label: "Inaccessible (<1.50 m / wheelchair=no)", badge: evBadgeHtml("Measured", "ev-measured"), color: "#dc2626" },
        { key: "bicycle_shared_evidence", label: "Bicycle & shared (isolated from WC)", badge: evBadgeHtml("Isolated", "ev-inferred"), color: "#ea580c" }
      ];
      const barHtml = rows.map((r) => {
        const d = CLASS_50[r.key] || {};
        const km = numOrNull(d.length_km);
        const segs = numOrNull(d.segments);
        const pct = numOrNull(d.share_pct);
        return `
          <div>
            <div class="bar-row-head">
              <dt>${r.badge} ${esc(r.label)}</dt>
              <dd class="mono">${formatKm(km)} (${fmtPct(pct)}) · ${fmtInt(segs)}</dd>
            </div>
            <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${pct !== null ? Math.min(100, Math.max(pct > 0 ? 1.5 : 0, pct)).toFixed(2) : 0}%;background:${r.color};"></div></div>
          </div>
        `;
      });
      if (STAIR_INFO) {
        barHtml.push(`
          <div style="padding-top:8px;border-top:1px dashed var(--border-subtle);">
            <div class="bar-row-head">
              <dt>${evBadgeHtml("Measured", "ev-measured")} Stairways (separate layer)</dt>
              <dd class="mono">${formatKm(STAIR_INFO.total_length_km)} · ${fmtInt(STAIR_INFO.total_segments)} total</dd>
            </div>
            <div class="cov-compare-note">
              ${fmtInt(STAIR_INFO.unramped_segments)} un-ramped · ${fmtInt(STAIR_INFO.bicycle_ramped_segments)} bike channel only · ${fmtInt(STAIR_INFO.wheelchair_ramped_segments)} WC-ramped
            </div>
          </div>
        `);
      }
      evEl.innerHTML = barHtml.join("");
    }

    // Verified wheelchair source breakdown
    const vsList = el("verifiedSourceList");
    const bySrcKm = SAFE_EVAL.verified_wheelchair_by_source_km || {};
    const bySrcCnt = SAFE_EVAL.verified_wheelchair_by_source_counts || {};
    const bySrcTr = SAFE_EVAL.verified_wheelchair_open_traffy_by_source || {};
    if (el("verifiedSubTotal")) {
      el("verifiedSubTotal").textContent = `${formatKm(SAFE_EVAL.verified_wheelchair_km)} · ${fmtInt(SAFE_EVAL.verified_wheelchair_segments)} segments`;
    }
    if (vsList) {
      const order = ["regulatory_width_and_surface", "osm_inferred_pedestrian_street", "node_curb_propagation", "osm_explicit", "cv_detection", "ground_truth_audit"];
      vsList.innerHTML = order
        .filter((k) => bySrcKm[k] !== undefined || bySrcCnt[k] !== undefined)
        .map((k) => {
          const info = SOURCE_PROVENANCE[k] || { badge: "ev-inferred", tag: "Inferred", label: k };
          const trN = numOrNull(bySrcTr[k]) || 0;
          const trTag = trN > 0 ? ` · <span style="color:#b45309;">${trN} open Traffy</span>` : "";
          return `
            <li>
              <span class="vs-left">${evBadgeHtml(info.tag, info.badge)} <span>${esc(info.label)}</span></span>
              <span class="mono">${fmtNum(bySrcKm[k], 2)} km (${fmtInt(bySrcCnt[k])})${trTag}</span>
            </li>
          `;
        }).join("");
    }
    if (el("boundaryFootnote") && CLASS_BBOX?.total) {
      el("boundaryFootnote").textContent =
        `50-district joined total: ${fmtInt(CLASS_50?.total?.segments)} segments (${formatKm(CLASS_50?.total?.length_km)}). ` +
        `Full bbox layer: ${fmtInt(CLASS_BBOX.total.segments)} segments (${formatKm(CLASS_BBOX.total.length_km)}) including perimeter ways outside official Khet polygons.`;
    }

    // 3. Raw OSM Missingness Bars (strictly raw_osm_missingness_pct)
    const missEl = el("missingnessBars");
    if (missEl) {
      const missRows = [
        { label: "Crossing kerb profile", val: RAW_MISS.crossing_kerb_unknown_pct, color: "#be123c" },
        { label: "Footway wheelchair tag", val: RAW_MISS.footway_wheelchair_unknown_pct, color: "#be123c" },
        { label: "Crossing tactile paving", val: RAW_MISS.crossing_tactile_unknown_pct, color: "#be123c" },
        { label: "Footway width (raw OSM)", val: RAW_MISS.footway_width_unknown_pct, color: "#0369a1" },
        { label: "Stairway ramp tag", val: RAW_MISS.stairs_ramp_unknown_pct, color: "#0369a1" },
        { label: "Footway surface material", val: RAW_MISS.footway_surface_unknown_pct, color: "#64748b" },
        { label: "Arterial road sidewalk (post-join)", val: RAW_MISS.arterial_road_sidewalk_unknown_pct, color: "#64748b" },
        { label: "All roads sidewalk (post-join)", val: RAW_MISS.road_sidewalk_unknown_pct, color: "#64748b" }
      ];
      missEl.innerHTML = missRows.map((row) => {
        const pct = numOrNull(row.val);
        return `
          <div>
            <div class="bar-row-head"><dt>${esc(row.label)}</dt><dd class="mono">${fmtPct(pct, 2)}</dd></div>
            <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${pct !== null ? Math.min(100, Math.max(0, pct)) : 0}%;background:${row.color};"></div></div>
          </div>
        `;
      }).join("");
    }

    // Width Coverage Side-by-Side (Raw OSM vs Post-CV)
    if (el("widthCoverageGrid")) {
      el("widthCoverageGrid").innerHTML = `
        <div class="cov-tile">
          <span class="cov-tile-label">Raw OSM width missing</span>
          <span class="cov-tile-val mono">${fmtPct(POST_COV.raw_osm_width_unknown_pct, 2)}</span>
          <span class="cov-tile-sub">${fmtInt(POST_COV.raw_osm_width_measured_count)} measured (${fmtPct(POST_COV.raw_osm_width_measured_pct, 2)})</span>
        </div>
        <div class="cov-tile">
          <span class="cov-tile-label">Post-CV &amp; audit width missing</span>
          <span class="cov-tile-val mono">${fmtPct(POST_COV.post_cv_width_unknown_pct, 2)}</span>
          <span class="cov-tile-sub">${fmtInt(POST_COV.total_observed_width_count)} observed (${fmtPct(POST_COV.total_observed_width_pct, 2)}): ${fmtInt(POST_COV.raw_osm_width_measured_count)} OSM + ${fmtInt(POST_COV.field_audit_width_measured_count)} audit + ${fmtInt(POST_COV.cv_width_measured_count)} CV</span>
        </div>
      `;
    }
    if (el("widthComplianceNote") && WIDTH_COMP) {
      el("widthComplianceNote").textContent =
        `Pedestrian width compliance (strictly matched domains): OSM/audit ${fmtInt(WIDTH_COMP.osm_compliant_ped_segments)} / ${fmtInt(WIDTH_COMP.osm_measured_ped_segments)} ` +
        `(${fmtPct(WIDTH_COMP.osm_compliant_pct, 1)}) ≥1.50 m · CV ${fmtInt(WIDTH_COMP.cv_compliant_ped_segments)} / ${fmtInt(WIDTH_COMP.cv_measured_ped_segments)} ` +
        `(${fmtPct(WIDTH_COMP.cv_compliant_pct, 1)}) ≥1.50 m · ${fmtInt(WIDTH_COMP.unknown_width_ped_segments)} unknown.`;
    }

    // 4. Reconciled CV Funnel
    const cvGrid = el("cvFunnelGrid");
    if (cvGrid) {
      const stages = [
        {
          num: "Stage 1 · Photos",
          val: fmtInt(CV_RECON.street_photos_evaluated_total),
          label: "Street photos inferred",
          desc: "MobileNetV3-Large on Traffy before/after, KartaView & Panoramax."
        },
        {
          num: "Stage 2 · Obstacles",
          val: fmtInt(CV_RECON.sqlite_cv_obstacle_records_total),
          label: "SQLite CV records",
          desc: `${fmtInt(CV_RECON.sqlite_cv_active_open_count)} active open + ${fmtInt(CV_RECON.sqlite_cv_traffy_after_resolved_count)} resolved after-photos.`
        },
        {
          num: "Stage 3 · Matched",
          val: fmtInt(CV_RECON.cv_matched_footways_count),
          label: "CV-matched footways",
          desc: `Spatially within 20 m (legacy cv_verified). ${fmtInt(CV_RECON.cv_obstacle_flagged_footways_count)} flagged with obstacles.`
        },
        {
          num: "Stage 4 · Guarded",
          val: fmtInt(CV_RECON.post_guardrail_cv_width_applied_count),
          label: "Guarded CV widths",
          desc: `${fmtInt(CV_RECON.post_guardrail_cv_width_narrow_barrier_count)} <1.5m barriers + ${fmtInt(CV_RECON.post_guardrail_cv_width_compliant_unblocked_count)} ≥1.5m unblocked (vs ${fmtInt(CV_RECON.pre_guardrail_raw_cv_width_candidates)} raw candidates).`
        },
        {
          num: "Stage 5 · Certified",
          val: `${fmtInt(CV_RECON.cv_promoted_verified_wheelchair_count)} (${formatKm(CV_RECON.cv_promoted_verified_wheelchair_km)})`,
          label: "CV-verified WC",
          desc: "Unblocked, ≤300 m locality-guarded, 0 open Traffy conflicts."
        }
      ];
      cvGrid.innerHTML = stages.map((s) => `
        <div class="cv-stage-card">
          <span class="cv-stage-num mono">${esc(s.num)}</span>
          <span class="cv-stage-val mono">${esc(s.val)}</span>
          <span class="cv-stage-label">${esc(s.label)}</span>
          <span class="cv-stage-desc">${esc(s.desc)}</span>
        </div>
      `).join("");
    }

    // Mode separation callout
    const thawi = districtFeatures.find((f) => f.properties.district_name_en === "Thawi Watthana");
    if (thawi && el("bikeCalloutText")) {
      el("bikeCalloutText").textContent =
        `In Thawi Watthana, bike lanes create a cycling score of ${thawi.properties._bikeDisplayScore ?? "—"}/100 while its wheelchair score is ${thawi.properties._displayScore ?? "—"}/100. ` +
        `Bike lanes and ramp:bicycle=yes stair channels never boost wheelchair scores or enter stair-avoiding wheelchair paths.`;
    }

    // 5. Data Source Cards
    const setSrc = (metricId, metricTxt, descId, descTxt) => {
      const m = el(metricId); if (m) m.textContent = metricTxt;
      const d = el(descId); if (d && descTxt) d.textContent = descTxt;
    };
    setSrc(
      "srcOsmMetric",
      formatKm(totalFootKm),
      "srcOsmDesc",
      `${fmtInt(SAFE_EVAL.district_footway_segments ?? SAFE_EVAL.total_footway_segments)} footpaths, ${fmtInt(SAFE_EVAL.total_crossings)} crossings, and ${fmtInt(SAFE_EVAL.total_stair_segments)} stairways across 50 districts.`
    );
    setSrc(
      "srcTraffyMetric",
      traffyTot !== null ? `${fmtInt(traffyTot)} reports` : "Unavailable",
      "srcTraffyDesc",
      traffyTot !== null
        ? `${fmtInt(traffyOp)} open and ${fmtInt(SAFE_TRAFFY_SUMMARY?.resolved_obstacles)} resolved BMA citizen reports.`
        : "No citizen reports loaded."
    );
    const cvPhotos = numOrNull(SAFE_CV_METRICS?.dataset_size ?? SAFE_CV_METRICS?.total_detections);
    setSrc(
      "srcCvMetric",
      cvPhotos !== null ? `${fmtInt(cvPhotos)} photos` : "Unavailable",
      "srcCvDesc",
      `${fmtInt(SAFE_EVAL.sub_1_50m_barriers_detected)} narrow (<1.5 m) barriers enforced. Only ${fmtInt(CV_RECON.cv_promoted_verified_wheelchair_count)} segments promoted to verified WC.`
    );
    const valLabeled = numOrNull(SAFE_VALIDATION?.n_labeled);
    const valTotal = numOrNull(SAFE_VALIDATION?.n_total);
    const valFw = SAFE_VALIDATION?.footway_wheelchair_verification || {};
    const valAerial = numOrNull(SAFE_VALIDATION?.aerial_only_count);
    const poleObs = numOrNull(SAFE_VALIDATION?.visible_barriers_counts?.poles_or_tree);
    const parkObs = numOrNull(SAFE_VALIDATION?.visible_barriers_counts?.parked_vehicle);
    setSrc(
      "srcValMetric",
      valLabeled !== null ? `${valLabeled} / ${valTotal ?? "—"} audited` : "Pending",
      "srcValDesc",
      valLabeled !== null
        ? `Weak VLM pseudo-audit (${fmtInt(valFw.tp)} TP / ${fmtInt(valFw.fp)} FP verified; ${fmtInt(valAerial)} aerial-only): poles/trees blocked ${fmtInt(poleObs)} sites and parked vehicles ${fmtInt(parkObs)}.`
        : "Visual audit not yet loaded."
    );

    if (el("caveatsSummaryBody")) {
      const trOverlap = numOrNull(SAFE_EVAL.verified_wheelchair_open_traffy_count);
      const longExcluded = numOrNull(SAFE_EVAL.local_curb_ramp_long_unsplit_ways_excluded);
      el("caveatsSummaryBody").textContent =
        `Automated VLM pseudo-audit labels (${valLabeled ?? "—"} sites) are weak proxies requiring human confirmation before publication claims. ` +
        `${fmtInt(trOverlap)} non-CV verified wheelchair segments still have open Traffy reports nearby (flagged on map tooltips). ` +
        `${fmtInt(longExcluded)} long unsplit ways were excluded by the 300 m curb-ramp locality guardrail. ` +
        `LightGBM ml_* predictions stay isolated in separate advisory columns and never alter OSM measured attributes, scores, or routing.`;
    }

    // Spotlight items
    const spotEl = el("spotlightItems");
    const audits = (CV_GT_GEOJSON.features || []).map((f) => f.properties || {});
    if (spotEl && audits.length > 0) {
      spotEl.innerHTML = audits.map((p) => `
        <div class="spotlight-item">
          <div class="spotlight-item-name">${esc(p.name_en || p.name)} <span lang="th" class="rank-thai">${esc(p.name || "")}</span></div>
          <div class="spotlight-item-meta">${evBadgeHtml("Measured", "ev-measured")} ${p.width_m ? `${parseFloat(Number(p.width_m).toFixed(2))} m wide · ` : ""}${p.kerb === "flush" ? "Flush granite paving" : "Lowered curbs"}</div>
          <p class="spotlight-item-notes">${esc(p.notes || "")}</p>
        </div>
      `).join("");
    }
    el("btnViewSpotlight")?.addEventListener("click", () => {
      const toggleAudit = el("toggleCvGt");
      if (toggleAudit && !toggleAudit.checked) {
        toggleAudit.checked = true;
        map.addLayer(cvGtLayerGroup);
        updateLegendVisibility();
      }
      selectDistrict("Samphanthawong", { panMap: true, customLatLon: [13.7388, 100.5082], customZoom: 16, switchTab: true });
      scrollToElement(el("explorer"), "start");
    });
  })();

  // Zero-404 Server Detection (works on localhost, 127.0.0.1, [::1], LAN IPs, --host 0.0.0.0)
  const isHttpOrigin = window.location.protocol === "http:" || window.location.protocol === "https:";
  const isGithubPages = window.location.hostname.toLowerCase().endsWith(".github.io");
  if (isHttpOrigin && !isGithubPages) {
    const healthCtrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    const healthTimer = healthCtrl ? setTimeout(() => healthCtrl.abort(), 2500) : null;
    fetch("/api/health", { cache: "no-store", signal: healthCtrl ? healthCtrl.signal : undefined })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && data.status === "ok") {
          liveApiReady = true;
          if (navEngineNote) {
            navEngineNote.textContent = "Live server active";
            navEngineNote.classList.add("is-live");
          }
        }
      })
      .catch(() => {})
      .finally(() => {
        if (healthTimer) clearTimeout(healthTimer);
      });
  }

  const appViewSections = Array.from(document.querySelectorAll("[data-app-view]"));
  const appViewLinks = Array.from(document.querySelectorAll("[data-view-link]"));
  const viewByHash = {
    "#explorer": "explore",
    "#top": "explore",
    "#corridors": "compare",
    "#trust-guide": "data"
  };

  function selectApplicationView(view, options = {}) {
    const activeView = ["explore", "compare", "data"].includes(view) ? view : "explore";
    appViewSections.forEach((section) => {
      section.hidden = section.dataset.appView !== activeView;
    });
    appViewLinks.forEach((link) => {
      if (link.dataset.viewLink === activeView) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    if (activeView === "explore") {
      requestAnimationFrame(() => map.invalidateSize());
    }
    if (options.scroll !== false) window.scrollTo({ top: 0, behavior: prefersReducedMotion ? "auto" : "smooth" });
  }

  appViewLinks.forEach((link) => {
    link.addEventListener("click", () => selectApplicationView(link.dataset.viewLink));
  });
  window.addEventListener("hashchange", () => {
    selectApplicationView(viewByHash[window.location.hash] || "explore");
  });
  selectApplicationView(viewByHash[window.location.hash] || "explore", { scroll: false });

  const btnOpenRoutePlanner = document.getElementById("btnOpenRoutePlanner");
  btnOpenRoutePlanner?.addEventListener("click", (event) => {
    event.preventDefault();
    if (window.location.hash !== "#explorer") window.location.hash = "explorer";
    selectApplicationView("explore");
    document.getElementById("tabPlan")?.click();
    setTimeout(() => scrollToElement(document.getElementById("inspectorCard"), "start"), 80);
  });

  let resizeTimer = null;
  window.addEventListener("resize", () => {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      map.invalidateSize();
      if (window.innerWidth >= 768 && mobilePopoverScrim) mobilePopoverScrim.hidden = true;
      if (window.innerWidth >= 1024 && btnMapInspectJump) btnMapInspectJump.classList.add("is-hidden");
    }, 150);
  });

  applyActiveLens("wheelchair");
  setTimeout(() => map.invalidateSize(), 100);
})();
