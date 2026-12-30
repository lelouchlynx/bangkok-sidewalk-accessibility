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
      context: "Rama IV corridor route avoiding stair crossings."
    },
    OD_01: {
      short: "Lumphini SW → NE",
      title: "Lumphini Park (Sala Daeng → Sarasin Gate)",
      context: "Continuous step-free park pathway shared by walkers and wheelchairs."
    },
    OD_02: {
      short: "Lumphini W → SE",
      title: "Lumphini Park (Ratchadamri → Rama IV Gate)",
      context: "Direct diagonal park path with zero mapped stair barriers."
    }
  };

  const TRIP_ORDER = ["OD_03", "OD_05", "OD_04", "OD_06", "OD_07", "OD_01", "OD_02"];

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

  const SAFE_VALIDATION = (typeof VALIDATION_METRICS === "object" && VALIDATION_METRICS) ? VALIDATION_METRICS : null;
  const SAFE_CV_METRICS = (typeof CV_METRICS === "object" && CV_METRICS) ? CV_METRICS : null;
  const SAFE_TRAFFY_SUMMARY = (typeof TRAFFY_SUMMARY === "object" && TRAFFY_SUMMARY) ? TRAFFY_SUMMARY : null;
  const SAFE_OBSTACLES_META = (typeof OBSTACLES_META === "object" && OBSTACLES_META) ? OBSTACLES_META : null;
  const SAFE_NARROW_GEOJSON = (typeof NARROW_BARRIERS_GEOJSON === "object" && NARROW_BARRIERS_GEOJSON)
    ? NARROW_BARRIERS_GEOJSON
    : { type: "FeatureCollection", features: [] };

  function getDisplayScore(rawScore) {
    return Math.round(Number(rawScore) || 0);
  }

  function getTier(displayScore) {
    if (displayScore >= 60) {
      return { key: "better", label: "Higher relative access", short: "Higher", range: "60+", fill: "#0369a1", stroke: "#0c4a6e", pillClass: "tier-better" };
    }
    if (displayScore >= 50) {
      return { key: "moderate", label: "Moderate", short: "Moderate", range: "50–59", fill: "#7dd3fc", stroke: "#0284c7", pillClass: "tier-moderate" };
    }
    if (displayScore >= 45) {
      return { key: "limited", label: "Limited", short: "Limited", range: "45–49", fill: "#fbbf24", stroke: "#b45309", pillClass: "tier-limited" };
    }
    return { key: "major", label: "Major gaps", short: "Major gaps", range: "<45", fill: "#be123c", stroke: "#881337", pillClass: "tier-major" };
  }

  function getCoverageBadge(confidenceRaw) {
    const pct = Math.round(Number(confidenceRaw) || 0);
    if (pct >= 70) return { label: `High map data coverage (${pct}%)`, short: `Coverage ${pct}%`, cls: "detail-high", pct };
    if (pct >= 45) return { label: `Moderate map data coverage (${pct}%)`, short: `Coverage ${pct}%`, cls: "detail-moderate", pct };
    return { label: `Sparse map data (${pct}%)`, short: `Sparse ${pct}%`, cls: "detail-sparse", pct };
  }

  function formatMeters(meters) {
    const m = Number(meters) || 0;
    if (m < 1000) return `${Math.round(m)} m`;
    if (m < 10000) return `~${(m / 1000).toFixed(1)} km`;
    return `~${Math.round(m / 1000).toLocaleString("en-US")} km`;
  }

  function formatKm(kmVal) {
    const km = Number(kmVal) || 0;
    if (km < 1) return `${Math.round(km * 1000)} m`;
    if (km < 10) return `~${km.toFixed(1)} km`;
    return `~${Math.round(km).toLocaleString("en-US")} km`;
  }

  function formatDuration(mins) {
    const m = Number(mins);
    if (!Number.isFinite(m) || m <= 0) return "";
    if (m < 1) return "<1 min";
    if (m < 60) return `${Math.round(m)} min`;
    const h = Math.floor(m / 60);
    const rem = Math.round(m % 60);
    return rem > 0 ? `${h}h ${rem}m` : `${h}h`;
  }

  function formatRoundedTen(n) {
    return Math.round(Number(n) / 10) * 10;
  }

  function scrollToElement(el, block = "start") {
    if (!el) return;
    el.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block });
  }

  // Normalize & precompute district score metadata
  const districtFeatures = (DISTRICTS_GEOJSON.features || []).map((feat) => {
    const p = feat.properties || {};
    p._displayScore = getDisplayScore(p.accessibility_score);
    p._tier = getTier(p._displayScore);
    p._coverage = getCoverageBadge(p.data_confidence_score);
    return feat;
  });

  const sortedByRank = [...districtFeatures].sort(
    (a, b) => Number(a.properties.accessibility_rank) - Number(b.properties.accessibility_rank)
  );

  // Hydrate Tier Counts
  const tierCounts = { ALL: districtFeatures.length, better: 0, moderate: 0, limited: 0, major: 0 };
  districtFeatures.forEach((f) => { tierCounts[f.properties._tier.key] += 1; });
  Object.entries({
    countAll: tierCounts.ALL,
    countBetter: tierCounts.better,
    countModerate: tierCounts.moderate,
    countLimited: tierCounts.limited,
    countMajor: tierCounts.major
  }).forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.textContent = String(val);
  });

  // Hydrate Hero Snapshot Cards & Footer from real datasets
  (() => {
    const totalFootKm = Number(EVAL_SUMMARY.total_footway_length_km || 3056.8);
    const wcKm = Number(EVAL_SUMMARY.verified_wheelchair_km || 44.1);
    const bikeKm = Number(EVAL_SUMMARY.bicycle_shared_evidence_km || 495.71);
    const unverifiedKm = Math.max(0, totalFootKm - wcKm - bikeKm);
    const wcPct = totalFootKm > 0 ? ((wcKm / totalFootKm) * 100).toFixed(1) : "0.0";
    const widthMissingPct = Math.round(Number(ERROR_AUDIT?.attribute_missingness_pct?.footway_width_unknown_pct ?? 95));
    const kerbMissingPct = Math.round(Number(ERROR_AUDIT?.attribute_missingness_pct?.crossing_kerb_unknown_pct ?? 100));
    const totalStairs = Number(EVAL_SUMMARY.total_stair_segments || 2656);
    const totalCrossings = Number(EVAL_SUMMARY.total_crossings || 17673);
    const narrowCount = Number(EVAL_SUMMARY.sub_1_50m_barriers_detected || 730);
    const traffyTotal = Number(SAFE_TRAFFY_SUMMARY?.total_obstacles ?? SAFE_OBSTACLES_META?.source_counts?.traffy ?? 0);
    const traffyOpen = Number(SAFE_TRAFFY_SUMMARY?.open_obstacles ?? 0);
    const cvCount = Number(SAFE_OBSTACLES_META?.source_counts?.cv ?? 0);
    const osmBarriersCount = Number(SAFE_OBSTACLES_META?.source_counts?.osm ?? (totalStairs + narrowCount));
    const allBarriersTotal = Number(SAFE_OBSTACLES_META?.source_counts?.total ?? (traffyTotal + cvCount + osmBarriersCount));

    const el = (id) => document.getElementById(id);
    if (el("snapVerifiedKm")) el("snapVerifiedKm").textContent = `${Math.round(wcKm)} km`;
    if (el("snapVerifiedShare")) el("snapVerifiedShare").textContent = `~${wcPct}% of ~${formatRoundedTen(totalFootKm).toLocaleString("en-US")} km paths`;
    if (el("snapUnverifiedPct")) el("snapUnverifiedPct").textContent = `~${widthMissingPct}%`;
    if (el("snapUnverifiedTag")) el("snapUnverifiedTag").textContent = `Missing width · ~${kerbMissingPct}% missing curb tags`;
    if (el("snapBarriersTotal")) el("snapBarriersTotal").textContent = allBarriersTotal.toLocaleString("en-US");
    if (el("snapBarriersTag")) el("snapBarriersTag").textContent = traffyOpen > 0 ? `${traffyOpen.toLocaleString("en-US")} open citizen reports` : "Mapped & reported";
    if (el("snapBarriersDesc")) {
      const parts = [
        `${totalStairs.toLocaleString("en-US")} stairways`,
        `${narrowCount.toLocaleString("en-US")} narrow (<1.5 m) paths`
      ];
      if (traffyTotal > 0) parts.push(`${traffyTotal.toLocaleString("en-US")} Traffy reports`);
      if (cvCount > 0) parts.push(`${cvCount.toLocaleString("en-US")} photo detections`);
      el("snapBarriersDesc").textContent = `${parts.join(", ")}.`;
    }
    if (el("layerUnverifiedLabel")) el("layerUnverifiedLabel").textContent = `All unverified paths (~${formatRoundedTen(unverifiedKm).toLocaleString("en-US")} km)`;
    if (el("layerBikeLabel")) el("layerBikeLabel").textContent = `Bike/shared lanes (~${formatRoundedTen(bikeKm).toLocaleString("en-US")} km, not WC-verified)`;
    if (el("footerStatsSpan")) {
      el("footerStatsSpan").textContent = `50 districts · ~${formatRoundedTen(totalFootKm).toLocaleString("en-US")} km mapped footpaths · ${totalCrossings.toLocaleString("en-US")} crossings · ${totalStairs.toLocaleString("en-US")} stairways.`;
    }
  })();

  // Populate Top 5 / Bottom 5 in Step 2 Overview
  function renderRankButtons(containerId, items) {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.innerHTML = items.map((f) => {
      const p = f.properties;
      return `
        <button type="button" class="rank-row" data-district="${esc(p.district_name_en)}">
          <span class="rank-row-left">
            <span class="rank-num mono">#${esc(p.accessibility_rank)}</span>
            <span class="rank-name">${esc(p.district_name_en)}</span>
          </span>
          <span class="tier-pill ${p._tier.pillClass} mono">${p._displayScore}</span>
        </button>
      `;
    }).join("");
  }
  renderRankButtons("topFiveList", sortedByRank.slice(0, 5));
  renderRankButtons("bottomFiveList", sortedByRank.slice(-5));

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
  let activeTab = "area";
  let pickMode = null; // null | "origin" | "dest"
  let navOrigin = null; // { lat, lon, label }
  let navDest = null;   // { lat, lon, label }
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
    activeTab = tabKey;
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
      const card = document.querySelector(".inspector-card");
      scrollToElement(card, "start");
    }
  }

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
    const isSel = selectedDistrictName === p.district_name_en;
    const matches = activeTierFilter === "ALL" || p._tier.key === activeTierFilter;
    return {
      fillColor: p._tier.fill,
      color: isSel || isHovered ? "#0f172a" : p._tier.stroke,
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
          layer.setStyle(styleDistrictFeature(feat, true));
          setStatusPill(`${p.district_name_en} · Score ${p._displayScore}/100 · Coverage ${p._coverage.pct}%`);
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

  // Verified Wheelchair Paths (Emerald)
  L.geoJSON(VERIFIED_WC_GEOJSON, {
    style: { color: "#059669", weight: 3.5, opacity: 0.95 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const widthText = p.width_m ? ` · ${Number(p.width_m).toFixed(1)} m wide` : "";
      const surf = p.surface && p.surface !== "unknown" ? ` · ${String(p.surface).replace(/_/g, " ")}` : "";
      const openTraffy = Number(p.traffy_open_count || 0);
      const srcTag = p.wheelchair_evidence_source === "osm_inferred_pedestrian_street"
        ? "Inferred pedestrian street"
        : (p.wheelchair_evidence_source === "osm_explicit" ? "Explicit OSM tag" : "Verified path");
      const traffyWarn = openTraffy > 0
        ? `<div class="tip-sub" style="color:#b45309;"><strong>Caution:</strong> ${openTraffy} open Traffy report(s) nearby.</div>`
        : `<div class="tip-sub">Still check locally for temporary barriers.</div>`;
      l.bindTooltip(
        `<strong>${esc(srcTag)}</strong><div class="tip-sub">${esc(p.name || "Accessible footpath")}${esc(widthText)}${esc(surf)}</div>${traffyWarn}`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(verifiedWCLayerGroup);

  // Mapped Permanent Barriers: Stairways + Narrow (<1.50m) Footways
  L.geoJSON(STAIRS_GEOJSON, {
    style: { color: "#dc2626", weight: 3.5, opacity: 0.9 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const steps = p.step_count ? `${esc(p.step_count)} steps` : "Stairway";
      const rampText = p.ramp === "yes" && p.wheelchair === "yes" ? "Wheelchair ramp tagged" : "No wheelchair ramp";
      l.bindTooltip(
        `<strong>Mapped stairway barrier</strong><div class="tip-sub">${esc(p.name || "Pedestrian steps")} · ${steps} · ${rampText}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(stairsAndNarrowLayerGroup);

  L.geoJSON(SAFE_NARROW_GEOJSON, {
    style: { color: "#b91c1c", weight: 3, dashArray: "5 4", opacity: 0.9 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const wm = p.width_m != null && Number.isFinite(Number(p.width_m))
        ? `${Number(p.width_m).toFixed(2)} m wide (&lt;1.50 m minimum)`
        : "Tagged inaccessible for wheelchairs";
      l.bindTooltip(
        `<strong>Mapped narrow / inaccessible path</strong><div class="tip-sub">${esc(p.name || "Footpath")} · ${wm}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(stairsAndNarrowLayerGroup);

  // Field Audit Spots (Violet)
  L.geoJSON(CV_GT_GEOJSON, {
    pointToLayer: (_, latlng) => L.circleMarker(latlng, {
      radius: isCoarsePointer ? 8 : 7,
      fillColor: "#7c3aed",
      color: "#ffffff",
      weight: 2,
      opacity: 1,
      fillOpacity: 0.95
    }),
    style: { color: "#7c3aed", weight: 5, opacity: 0.95 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const title = p.name_en || p.name || "Field check spot";
      const widthText = p.width_m ? `${Number(p.width_m).toFixed(1)} m wide` : "Checked width";
      const curbText = p.kerb === "flush" ? "Flush paving" : (p.kerb === "lowered" ? "Lowered curb" : "Checked curb");
      l.bindTooltip(
        `<strong>Field check (Street View)</strong><div class="tip-sub">${esc(title)} · ${esc(widthText)} · ${esc(curbText)}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(cvGtLayerGroup);

  // Bike & Shared Lanes (Optional, NOT wheelchair-verified)
  L.geoJSON(BIKE_SHARED_GEOJSON, {
    style: { color: "#ea580c", weight: 2.5, dashArray: "6 5", opacity: 0.88 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      l.bindTooltip(
        `<strong>Bike / shared lane (not wheelchair-verified)</strong><div class="tip-sub">${esc(p.name || "Shared corridor")} · Excluded from wheelchair scores.</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(bikeSharedLayerGroup);

  // Lazy-Loaded Unverified Footpaths
  let walkableRendered = false;
  let walkableLoading = false;
  function initWalkableLayer(geojsonData) {
    if (walkableRendered || !geojsonData) return;
    L.geoJSON(geojsonData, {
      style: { color: "#64748b", weight: 1.5, opacity: 0.65 },
      onEachFeature: (f, l) => {
        const p = f.properties || {};
        l.bindTooltip(
          `<strong>Unverified path</strong><div class="tip-sub">${esc(p.name || "Mapped footpath")} · Missing width or curb-ramp details.</div>`,
          { className: "bkk-tooltip", sticky: true }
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
  const pillReportedBarriers = document.getElementById("pillReportedBarriers");
  const toggleObstaclesPanel = document.getElementById("toggleObstaclesPanel");

  function updateLegendVisibility() {
    const legMap = {
      wc: pillVerified?.classList.contains("active"),
      stairs: pillStairsNarrow?.classList.contains("active"),
      obstacles: pillReportedBarriers?.classList.contains("active"),
      audit: document.getElementById("toggleCvGt")?.checked,
      bike: document.getElementById("toggleBikeShared")?.checked,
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

  document.getElementById("toggleDistricts")?.addEventListener("change", (e) => {
    if (e.target.checked) map.addLayer(districtLayerGroup);
    else map.removeLayer(districtLayerGroup);
  });
  document.getElementById("toggleCvGt")?.addEventListener("change", (e) => {
    if (e.target.checked) map.addLayer(cvGtLayerGroup);
    else map.removeLayer(cvGtLayerGroup);
    updateLegendVisibility();
  });
  document.getElementById("toggleBikeShared")?.addEventListener("change", (e) => {
    if (e.target.checked) map.addLayer(bikeSharedLayerGroup);
    else map.removeLayer(bikeSharedLayerGroup);
    updateLegendVisibility();
  });
  document.getElementById("toggleWalkable")?.addEventListener("change", (e) => {
    if (e.target.checked) ensureWalkableLayerLoaded();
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

  // Layers Popover
  const btnLayers = document.getElementById("btnLayers");
  const layersPopover = document.getElementById("layersPopover");
  const btnCloseLayers = document.getElementById("btnCloseLayers");
  function setLayersOpen(open) {
    if (!btnLayers || !layersPopover) return;
    btnLayers.setAttribute("aria-expanded", String(open));
    layersPopover.hidden = !open;
  }
  btnLayers?.addEventListener("click", (e) => {
    e.stopPropagation();
    setLayersOpen(layersPopover.hidden);
  });
  btnCloseLayers?.addEventListener("click", () => {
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
    const filtered = sortedByRank.filter((f) => {
      const p = f.properties;
      const directMatch =
        String(p.district_name_en || "").toLowerCase().includes(q) ||
        String(p.name || "").toLowerCase().includes(q);
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const matchTier = activeTierFilter === "ALL" || p._tier.key === activeTierFilter;
      return (!q || directMatch || Boolean(hubMatch)) && matchTier;
    });

    const countText = document.getElementById("drawerCountText");
    if (countText) countText.textContent = `Showing ${filtered.length} of ${sortedByRank.length} districts`;

    if (!districtListEl) return;
    if (filtered.length === 0) {
      districtListEl.innerHTML = `<div class="d-empty">No district matched "<strong>${esc(q)}</strong>". Try Asok, Silom, Yaowarat, or Bang Wa.</div>`;
      return;
    }

    districtListEl.innerHTML = filtered.map((f) => {
      const p = f.properties;
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const focusAttr = hubMatch?.focusLatLon ? esc(JSON.stringify(hubMatch.focusLatLon)) : "";
      const isActive = selectedDistrictName === p.district_name_en;
      return `
        <button type="button" class="district-item${isActive ? " active" : ""}" data-name="${esc(p.district_name_en)}" data-focus="${focusAttr}" aria-pressed="${isActive}">
          <span class="d-item-left">
            <span class="tier-dot" style="background:${p._tier.fill};" aria-hidden="true"></span>
            <span class="d-item-text">
              <span class="d-item-name">#${esc(p.accessibility_rank)} ${esc(p.district_name_en)}</span>
              <span class="d-item-sub"><span lang="th">${esc(p.name)}</span> · ${esc(p._coverage.short)}</span>
              ${hubMatch ? `<span class="d-item-hub">${esc(hubMatch.label)}</span>` : ""}
            </span>
          </span>
          <span class="tier-pill ${p._tier.pillClass} mono">${p._displayScore}</span>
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

    el("dcRankLine").textContent = `#${p.accessibility_rank} of 50 districts`;
    el("dcTitle").textContent = p.district_name_en;
    el("dcThai").textContent = p.name;

    const scorePill = el("dcScorePill");
    scorePill.className = `tier-pill mono ${p._tier.pillClass}`;
    scorePill.textContent = `Condition ${p._displayScore}/100 · ${p._tier.short}`;

    const covBadge = el("dcCoverageBadge");
    covBadge.className = `detail-badge ${p._coverage.cls}`;
    covBadge.textContent = p._coverage.label;

    el("dcSparseNote")?.classList.toggle("is-hidden", p._coverage.pct >= 45);

    const hubsEl = el("dcHubs");
    const hubInfo = DISTRICT_HUBS_INDEX[p.district_name_en];
    if (hubInfo) {
      hubsEl.textContent = `Key areas: ${hubInfo.label}`;
      hubsEl.classList.remove("is-hidden");
    } else {
      hubsEl.classList.add("is-hidden");
    }

    const totalKm = Number(p.footway_length_km || 0);
    const verKm = Number(p.verified_wheelchair_km || 0);
    const verPct = totalKm > 0 ? Math.round((verKm / totalKm) * 100) : 0;
    const stairsCnt = Number(p.unramped_barrier_stairs ?? p.stair_segments ?? 0);
    const narrowCnt = Number(p.narrow_barrier_segments || 0);
    const openReports = Number(p.traffy_open_unique_count ?? p.traffy_open_count ?? 0);
    const totalReports = Number(p.traffy_obstacle_count || 0);

    el("dcTakeaway").textContent =
      `Of ${formatKm(totalKm)} of mapped footpaths, ${formatKm(verKm)} (~${verPct}%) have verified width or curb records. ` +
      `There are ${stairsCnt} un-ramped stairways, ${narrowCnt} narrow (<1.5 m) segments, and ${openReports.toLocaleString("en-US")} unique open citizen barrier reports in this district.`;

    el("dcStatsGrid").innerHTML = [
      { label: "Verified paths", val: formatKm(verKm), sub: `of ${formatKm(totalKm)} mapped` },
      { label: "Stairs & narrow (<1.5 m)", val: `${stairsCnt + narrowCnt}`, sub: `${stairsCnt} stairs · ${narrowCnt} narrow` },
      { label: "Crossings", val: `${Number(p.crossing_count || 0).toLocaleString("en-US")}`, sub: `${Number(p.signalized_crossings || 0)} signalized` },
      { label: "Reported street barriers", val: `${openReports.toLocaleString("en-US")} open`, sub: `${totalReports.toLocaleString("en-US")} seg-linked hits` }
    ].map((s) => `
      <div class="dc-stat-box">
        <span class="dc-stat-label">${esc(s.label)}</span>
        <span class="dc-stat-val mono">${esc(s.val)}</span>
        <span class="dc-stat-sub">${esc(s.sub)}</span>
      </div>
    `).join("");

    const subscores = [
      { id: "tip-cont", label: "Step-free network (25%)", val: getDisplayScore(p.subscore_continuity), help: "Blends real largest-connected-component (LCC) wheelchair continuity (50%), walkable-vs-stair share (35%), and step-free rate (15%)." },
      { id: "tip-cross", label: "Crossing safety (20%)", val: getDisplayScore(p.subscore_crossings), help: "Share of crossings with signals, markings, lowered curbs, and tactile paving." },
      { id: "tip-bar", label: "Stair & obstacle freedom (20%)", val: getDisplayScore(p.subscore_barrier_free), help: "Per-km penalties for un-ramped stairways, narrow (<1.5 m) barriers, physical obstacles, and deduplicated open Traffy barrier reports." },
      { id: "tip-ver", label: "Verified paths (20%)", val: getDisplayScore(p.subscore_verified_wheelchair), help: "Share of paths confirmed ≥1.5 m wide, smooth, or ramped/flush (strictly excluding bike lanes; 72 non-CV verified segments citywide still carry open Traffy reports)." },
      { id: "tip-cov", label: "Known arterial sidewalk-tag ratio (15%)", val: getDisplayScore(p.subscore_coverage), help: "Bayesian-shrunk share of known arterial roads with confirmed sidewalks (80%; ~49% remain unknown, flattened by prior) plus log-damped footway-to-road ratio (20%)." }
    ];
    el("dcSubscores").innerHTML = subscores.map((s) => `
      <div>
        <div class="subscore-head">
          <span class="subscore-label-wrap">
            <span>${esc(s.label)}</span>
            <button type="button" class="btn-help-tip" aria-expanded="false" aria-controls="${esc(s.id)}" aria-label="Explain ${esc(s.label)}">?</button>
          </span>
          <strong class="mono">${s.val}/100</strong>
        </div>
        <div class="subscore-track" aria-hidden="true">
          <div class="subscore-fill" style="width:${Math.min(100, Math.max(0, s.val))}%;background:${p._tier.fill};"></div>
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
      auditNoteEl.innerHTML = `<strong>Field check recorded:</strong> Street View inspections confirmed flush/lowered paving on ${esc(names)}. Temporary obstructions can still occur.`;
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
    setStatusPill(`${p.district_name_en} · Score ${p._displayScore}/100 · Coverage ${p._coverage.pct}%`);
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
      const lat = Number(ob.lat);
      const lon = Number(ob.lon);
      if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
      const src = String(ob.source || "traffy").toLowerCase();
      const isOpen = ob.is_open !== false;
      const fill = src === "cv" ? "#7c3aed" : (src === "osm" ? "#dc2626" : (isOpen ? "#d97706" : "#64748b"));
      const srcClass = src === "cv" ? "obs-src-cv" : (src === "osm" ? "obs-src-osm" : "obs-src-traffy");
      const srcLabel = src === "cv" ? "Photo CV" : (src === "osm" ? "OSM Mapped" : "Traffy Report");
      const stateBadge = src === "traffy"
        ? `<span class="obs-state-badge ${isOpen ? "obs-state-open" : "obs-state-resolved"}">${isOpen ? "Open" : "Resolved"}</span>`
        : (src === "osm" ? `<span class="obs-state-badge obs-state-open">Permanent</span>` : "");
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
        radius: isCoarsePointer ? 7 : (src === "osm" ? 5 : 6),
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
    const lat = Number(btn.dataset.lat);
    const lon = Number(btn.dataset.lon);
    const marker = obstacleMarkerMap.get(btn.dataset.focusObs);
    if (Number.isFinite(lat) && Number.isFinite(lon)) {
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
        const totalAll = Number(SAFE_OBSTACLES_META?.source_counts?.total ?? 45673).toLocaleString("en-US");
        obsStatusNote.textContent = `Showing ${filtered.length} sample barrier(s) in view (run local server for all ${totalAll} records).`;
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

  // Initialize empty state for Barriers list
  if (obsVisibleList) {
    obsVisibleList.innerHTML = `<div class="d-empty">Turn on <strong>Show reported barriers on map</strong> above to inspect citizen reports and photo detections.</div>`;
  }

  // Step 4: Advisory Path Comparison (Unified for Pre-Computed OD & Live /api/route)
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

  function setRouteLegendVisible(show) {
    ["route-foot", "route-wc"].forEach((k) => {
      const el = document.querySelector(`.legend-item[data-leg="${k}"]`);
      if (el) el.classList.toggle("is-hidden", !show);
    });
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
    setRouteLegendVisible(false);
    document.querySelectorAll(".trip-card, .preset-chip").forEach((c) => c.classList.remove("active"));
    setNavFeedback("");
  }
  btnClearActiveRoute?.addEventListener("click", clearActivePath);

  function renderPathDecisionSummary(r, titleText) {
    if (!r || !navResultsWrap) return;
    const amb = r.ambulatory;
    const wc = r.wheelchair;
    const wcReachable = Boolean(r.reachable_wheelchair && wc);
    const stairs = Number(amb?.stairs_traversed || 0);
    const avoided = Number(r.stairs_avoided || 0);

    document.getElementById("decisionTitle").textContent = titleText || "Path comparison";
    const badge = document.getElementById("decisionBadge");
    if (!wcReachable) {
      badge.className = "trip-impact-badge impact-blocked";
      badge.textContent = "No mapped stair-free path";
    } else if (r.detour_ratio && r.detour_ratio > 1.005) {
      const ratioStr = r.detour_ratio >= 10 ? `${Math.round(r.detour_ratio)}x longer` : `${r.detour_ratio.toFixed(1)}x longer`;
      badge.className = "trip-impact-badge impact-detour";
      badge.textContent = `Detour · ${ratioStr}`;
    } else {
      badge.className = "trip-impact-badge impact-stepfree";
      badge.textContent = "Stair-free estimate";
    }

    const wcNote = wcReachable
      ? [
          formatDuration(wc.estimated_duration_min),
          avoided > 0 ? `avoids ${avoided} stair${avoided === 1 ? "" : "s"}` : "0 mapped stairs"
        ].filter(Boolean).join(" · ")
      : "No mapped stair-free connection";
    const ambNote = amb
      ? [
          formatDuration(amb.estimated_duration_min),
          stairs === 0 ? "0 mapped stairs" : `${stairs} stair${stairs === 1 ? "" : "s"}`
        ].filter(Boolean).join(" · ")
      : "Unavailable";

    navCompareGrid.innerHTML = `
      <div class="decision-mode-card ${wcReachable ? "is-wc" : "is-blocked"}">
        <span class="decision-mode-label">Stair-avoiding estimate</span>
        <span class="decision-mode-dist mono">${esc(wcReachable ? formatMeters(wc.distance_m) : "Blocked")}</span>
        <span class="decision-mode-note">${esc(wcNote)}</span>
      </div>
      <div class="decision-mode-card is-walk">
        <span class="decision-mode-label">Shortest walk (stairs incl.)</span>
        <span class="decision-mode-dist mono">${esc(amb ? formatMeters(amb.distance_m) : "N/A")}</span>
        <span class="decision-mode-note">${esc(ambNote)}</span>
      </div>
    `;

    // Path Evidence Composition Bar
    const evBox = document.getElementById("pathEvidenceBox");
    if (wcReachable && Number(wc.distance_m) > 0) {
      const dist = Number(wc.distance_m);
      const verM = Number(wc.verified_wheelchair_m || 0);
      const roadM = Number(wc.roadway_connector_m || 0);
      const unvM = Number(wc.walkable_unverified_m != null ? wc.walkable_unverified_m : Math.max(0, dist - verM - roadM));
      const verPct = Math.round((verM / dist) * 100);
      const roadPct = Math.round((roadM / dist) * 100);
      const unvPct = Math.max(0, 100 - verPct - roadPct);

      document.getElementById("pathEvidencePctLabel").textContent = `${verPct}% verified`;
      document.getElementById("pathEvidenceBar").innerHTML = `
        <div class="stacked-seg-verified" style="width:${verPct}%"></div>
        <div class="stacked-seg-unverified" style="width:${unvPct}%"></div>
        <div class="stacked-seg-road" style="width:${roadPct}%"></div>
      `;
      const obsCount = Number(wc.obstacle_exposure_count || 0);
      const obsAvoided = Number(r.obstacles_avoided_count || 0);
      const rows = [
        `<li><span>Verified path (≥1.5 m / ramped)</span><strong class="mono">${verPct}% · ${esc(formatMeters(verM))}</strong></li>`,
        `<li><span>Unverified path (check locally)</span><strong class="mono">${unvPct}% · ${esc(formatMeters(unvM))}</strong></li>`
      ];
      if (roadM > 0) rows.push(`<li><span>Roadway connector (no sidewalk tag)</span><strong class="mono">${esc(formatMeters(roadM))}</strong></li>`);
      if (obsCount > 0 || obsAvoided > 0) {
        rows.push(`<li><span>Reported barriers along path</span><strong class="mono">${obsCount}${obsAvoided > 0 ? ` (${obsAvoided} avoided)` : ""}</strong></li>`);
      }
      document.getElementById("pathEvidenceList").innerHTML = rows.join("");
      evBox.hidden = false;
    } else {
      evBox.hidden = true;
    }

    // Warnings
    const warnEl = document.getElementById("decisionWarnings");
    const warnings = Array.isArray(wc?.warnings) ? [...wc.warnings] : [];
    if (!wcReachable) warnings.unshift("Un-ramped stairs or barriers disconnect this pair in the mapped network. Plan an alternative crossing or transport.");
    if (wcReachable && Number(wc.verified_wheelchair_m || 0) / Math.max(1, Number(wc.distance_m)) < 0.25) {
      warnings.push("Most of this estimate uses unverified footpaths — confirm curb ramps and clear width locally.");
    }
    if (warnings.length > 0) {
      warnEl.innerHTML = warnings.map((w) => `<li>${esc(w)}</li>`).join("");
      warnEl.classList.remove("is-hidden");
    } else {
      warnEl.classList.add("is-hidden");
    }

    // Street-by-street corridor segments (only when turn_by_turn is present)
    if (wc && Array.isArray(wc.turn_by_turn) && wc.turn_by_turn.length > 0) {
      navDirectionsBody.innerHTML = `
        <h4 class="nav-dir-group-title">Stair-avoiding segments</h4>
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
      const ambHtml = `<strong>Shortest walk</strong><div class="tip-sub">${esc(formatMeters(r.ambulatory.distance_m))} · ${esc(r.ambulatory.stairs_traversed || 0)} stair(s)</div>`;
      r.ambulatory.coords_segments.forEach((seg) => {
        L.polyline(seg, { color: "#334155", weight: 3.5, dashArray: "7 5", opacity: 0.9 })
          .bindTooltip(ambHtml, { className: "bkk-tooltip" })
          .bindPopup(ambHtml)
          .addTo(activeRouteLayerGroup);
        seg.forEach((pt) => boundsPts.push(pt));
      });
    }
    if (r.wheelchair?.coords_segments) {
      const wcHtml = `<strong>Stair-avoiding estimate</strong><div class="tip-sub">${esc(formatMeters(r.wheelchair.distance_m))} · Advisory only</div>`;
      r.wheelchair.coords_segments.forEach((seg) => {
        L.polyline(seg, { color: "#ffffff", weight: 7.5, opacity: 0.95 }).addTo(activeRouteLayerGroup);
        L.polyline(seg, { color: "#059669", weight: 4.5, opacity: 0.98 })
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
    setRouteLegendVisible(true);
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

  // Render OD Preset Chips inside Step 4 & Crossing Cards below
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
        const wcReachable = Boolean(r.reachable_wheelchair && wc);
        const stairs = Number(amb?.stairs_traversed || 0);
        const avoided = Number(r.stairs_avoided || 0);

        let badgeHtml = `<span class="trip-impact-badge impact-stepfree">Stair-free</span>`;
        if (!wcReachable) badgeHtml = `<span class="trip-impact-badge impact-blocked">No mapped stair-free path</span>`;
        else if (r.detour_ratio && r.detour_ratio > 1.005) {
          const label = r.detour_ratio >= 10 ? `${Math.round(r.detour_ratio)}x longer` : `${r.detour_ratio.toFixed(1)}x longer`;
          badgeHtml = `<span class="trip-impact-badge impact-detour">${esc(label)} (+${esc(formatMeters(r.detour_extra_m || 0))})</span>`;
        }

        return `
          <article class="trip-card" data-od-id="${esc(r.od_id)}">
            <div>
              <div class="trip-card-head">
                <h3 class="trip-title">${esc(meta.title)}</h3>
                ${badgeHtml}
              </div>
              <div class="trip-compare" style="margin-top:10px;">
                <div class="trip-mode-box">
                  <span class="trip-mode-label">Shortest walk</span>
                  <span class="trip-mode-val mono">${esc(amb ? formatMeters(amb.distance_m) : "N/A")}</span>
                  <span class="trip-mode-note">${stairs === 0 ? "0 stairways" : `${stairs} stairway${stairs === 1 ? "" : "s"}`}</span>
                </div>
                <div class="trip-mode-box">
                  <span class="trip-mode-label">Stair-avoiding estimate</span>
                  <span class="trip-mode-val mono ${wcReachable ? "is-wc" : "is-blocked"}">${esc(wcReachable ? formatMeters(wc.distance_m) : "Blocked")}</span>
                  <span class="trip-mode-note">${wcReachable ? (avoided > 0 ? `Avoids ${avoided} stair${avoided === 1 ? "" : "s"}` : "0 mapped stairs") : "Disconnected"}</span>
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
      sortedByRank.forEach((f) => {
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
    setNavFeedback("Checking stair-avoiding path estimate...");
    try {
      const url = `/api/route?orig=${navOrigin.lat},${navOrigin.lon}&dest=${navDest.lat},${navDest.lon}&mode=wheelchair&avoid_obstacles=${avoid}`;
      const resp = await fetch(url);
      const r = await resp.json();
      if (!resp.ok) throw new Error(r.error || "Could not check path");
      const title = `${navOrigin.label} → ${navDest.label}`;
      plotPathOnMap(r, title);
      renderPathDecisionSummary(r, title);
      setNavFeedback(r.obstacles_avoided_count > 0 ? `Rerouted around ${r.obstacles_avoided_count} reported barrier segment(s).` : "Advisory comparison ready.");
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
      setNavFeedback(navDest ? "Origin set to map center. Check stair-avoiding path." : "Origin set to map center. Now select Destination (B).");
    } else {
      navDest = pt;
      if (navDestInput) navDestInput.value = pt.label;
      drawEndpoints();
      if (navOrigin && liveApiReady) executeCustomPathCheck();
      else setNavFeedback(navOrigin ? "Destination set to map center. Check stair-avoiding path." : "Destination set to map center. Now select Origin (A).");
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
      setNavFeedback(navDest ? "Origin set. Tap Check stair-avoiding path." : "Origin set. Now select Destination (B).");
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

  // Trust & Data Reality Section Hydration
  (() => {
    const miss = ERROR_AUDIT.attribute_missingness_pct || {};
    const missEl = document.getElementById("missingnessBars");
    if (missEl) {
      missEl.innerHTML = [
        { label: "Crossings lacking curb-ramp info", pct: Math.round(Number(miss.crossing_kerb_unknown_pct ?? 100)), color: "#be123c" },
        { label: "Crossings lacking tactile paving", pct: Math.round(Number(miss.crossing_tactile_unknown_pct ?? 100)), color: "#be123c" },
        { label: "Footpaths lacking width records", pct: Math.round(Number(miss.footway_width_unknown_pct ?? 98)), color: "#0369a1" },
        { label: "Stairways lacking ramp info", pct: Math.round(Number(miss.stairs_ramp_unknown_pct ?? 89)), color: "#0369a1" },
        { label: "Footpaths lacking surface info", pct: Math.round(Number(miss.footway_surface_unknown_pct ?? 69)), color: "#64748b" },
        { label: "Arterial roads lacking sidewalk tag", pct: Math.round(Number(miss.arterial_road_sidewalk_unknown_pct ?? 50)), color: "#64748b" }
      ].map((row) => `
        <div>
          <div class="bar-row-head"><dt>${esc(row.label)}</dt><dd class="mono">~${row.pct}%</dd></div>
          <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${Math.min(100, Math.max(0, row.pct))}%;background:${row.color};"></div></div>
        </div>
      `).join("");
    }

    const totalKm = Number(EVAL_SUMMARY.total_footway_length_km || 3056.8);
    const wcKm = Number(EVAL_SUMMARY.verified_wheelchair_km || 44.1);
    const bikeKm = Number(EVAL_SUMMARY.bicycle_shared_evidence_km || 495.71);
    const unvKm = Math.max(0, totalKm - wcKm - bikeKm);
    const evEl = document.getElementById("evidenceBars");
    if (evEl) {
      evEl.innerHTML = [
        { label: "Verified paths", valText: `${Math.round(wcKm)} km (~${((wcKm / totalKm) * 100).toFixed(1)}%)`, pct: Math.max(2, (wcKm / totalKm) * 100), color: "#059669" },
        { label: "Bike/shared lanes (not WC-verified)", valText: `~${formatRoundedTen(bikeKm)} km (~${Math.round((bikeKm / totalKm) * 100)}%)`, pct: (bikeKm / totalKm) * 100, color: "#ea580c" },
        { label: "Unverified paths (missing details)", valText: `~${formatRoundedTen(unvKm).toLocaleString("en-US")} km (~${Math.round((unvKm / totalKm) * 100)}%)`, pct: (unvKm / totalKm) * 100, color: "#64748b" }
      ].map((row) => `
        <div>
          <div class="bar-row-head"><dt>${esc(row.label)}</dt><dd class="mono">${esc(row.valText)}</dd></div>
          <div class="bar-track" aria-hidden="true"><div class="bar-fill" style="width:${Math.min(100, row.pct).toFixed(1)}%;background:${row.color};"></div></div>
        </div>
      `).join("");
    }

    const thawi = districtFeatures.find((f) => f.properties.district_name_en === "Thawi Watthana");
    if (thawi) {
      document.getElementById("bikeCalloutText").textContent =
        `In Thawi Watthana, bike lanes create a cycling score of ${getDisplayScore(thawi.properties.bicycle_mobility_score)}/100 while its wheelchair condition score is ${thawi.properties._displayScore}/100. Bike lanes and stair bike channels (ramp:bicycle=yes) never count as verified wheelchair paths.`;
    }

    const setSrc = (metricId, metricTxt, descId, descTxt) => {
      const m = document.getElementById(metricId); if (m) m.textContent = metricTxt;
      const d = document.getElementById(descId); if (d && descTxt) d.textContent = descTxt;
    };

    setSrc(
      "srcOsmMetric",
      `~${formatRoundedTen(totalKm).toLocaleString("en-US")} km paths`,
      "srcOsmDesc",
      `${Number(EVAL_SUMMARY.total_footway_segments || 0).toLocaleString("en-US")} footpaths, ${Number(EVAL_SUMMARY.total_crossings || 0).toLocaleString("en-US")} crossings, and ${Number(EVAL_SUMMARY.total_stair_segments || 0).toLocaleString("en-US")} stairways across 50 districts.`
    );

    const traffyTot = Number(SAFE_TRAFFY_SUMMARY?.total_obstacles ?? SAFE_OBSTACLES_META?.source_counts?.traffy ?? 0);
    const traffyOp = Number(SAFE_TRAFFY_SUMMARY?.open_obstacles ?? 0);
    setSrc(
      "srcTraffyMetric",
      traffyTot > 0 ? `${traffyTot.toLocaleString("en-US")} reports` : "Unavailable",
      "srcTraffyDesc",
      traffyTot > 0 ? `${traffyOp.toLocaleString("en-US")} open and ${Number(SAFE_TRAFFY_SUMMARY?.resolved_obstacles ?? (traffyTot - traffyOp)).toLocaleString("en-US")} resolved BMA citizen reports.` : "No citizen reports loaded."
    );

    const cvPhotos = Number(SAFE_CV_METRICS?.dataset_size ?? SAFE_CV_METRICS?.total_detections ?? 0);
    const narrowN = Number(EVAL_SUMMARY.sub_1_50m_barriers_detected || 0);
    setSrc(
      "srcCvMetric",
      cvPhotos > 0 ? `${cvPhotos.toLocaleString("en-US")} photos` : "Field checks only",
      "srcCvDesc",
      `${narrowN.toLocaleString("en-US")} narrow (<1.5 m) barriers enforced. A 300 m locality limit prevents one photo from over-certifying a whole street.`
    );

    const valLabeled = Number(SAFE_VALIDATION?.n_labeled ?? 0);
    const valFw = SAFE_VALIDATION?.footway_wheelchair_verification || {};
    const valAerial = Number(SAFE_VALIDATION?.aerial_only_count ?? 0);
    const poleObs = Number(SAFE_VALIDATION?.visible_barriers_counts?.poles_or_tree ?? 0);
    const parkObs = Number(SAFE_VALIDATION?.visible_barriers_counts?.parked_vehicle ?? 0);
    setSrc(
      "srcValMetric",
      valLabeled > 0 ? `${valLabeled} / ${Number(SAFE_VALIDATION?.n_total ?? 180)} audited` : "Pending",
      "srcValDesc",
      valLabeled > 0
        ? `Weak VLM pseudo-audit (${Number(valFw.tp ?? 0)} TP / ${Number(valFw.fp ?? 0)} FP verified; ${valAerial} aerial-only): poles/trees blocked ${poleObs} sites and parked vehicles blocked ${parkObs}.`
        : "Visual audit not yet loaded."
    );

    // Spotlight items
    const spotEl = document.getElementById("spotlightItems");
    const audits = (CV_GT_GEOJSON.features || []).map((f) => f.properties || {});
    if (spotEl && audits.length > 0) {
      spotEl.innerHTML = audits.map((p) => `
        <div class="spotlight-item">
          <div class="spotlight-item-name">${esc(p.name_en || p.name)} <span lang="th" class="rank-thai">${esc(p.name || "")}</span></div>
          <div class="spotlight-item-meta">${p.width_m ? `${parseFloat(Number(p.width_m).toFixed(2))} m wide · ` : ""}${p.kerb === "flush" ? "Flush granite paving" : "Lowered curbs"}</div>
          <p class="spotlight-item-notes">${esc(p.notes || "")}</p>
        </div>
      `).join("");
    }
    document.getElementById("btnViewSpotlight")?.addEventListener("click", () => {
      const toggleAudit = document.getElementById("toggleCvGt");
      if (toggleAudit && !toggleAudit.checked) {
        toggleAudit.checked = true;
        map.addLayer(cvGtLayerGroup);
        updateLegendVisibility();
      }
      selectDistrict("Samphanthawong", { panMap: true, customLatLon: [13.7388, 100.5082], customZoom: 16, switchTab: true });
      scrollToElement(document.getElementById("explorer"), "start");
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

  // Keep Leaflet crisp across responsive layout switches
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => map.invalidateSize(), 150);
  });

  renderDistrictList();
  setTimeout(() => map.invalidateSize(), 100);
})();
