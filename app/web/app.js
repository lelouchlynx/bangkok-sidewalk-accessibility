(() => {
  "use strict";

  const DEFAULT_CENTER = [13.742, 100.520];
  const DEFAULT_ZOOM = 12;
  const prefersReducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const DISTRICT_HUBS_INDEX = {
    "Phasi Charoen": {
      keywords: ["bang wa", "บางหว้า", "bts bang wa", "mrt bang wa", "phetkasem", "เพชรเกษม", "bang phai", "บางไผ่", "phae charoen", "seacon bangkae", "siam university", "khlong bang luang"],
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
      keywords: ["silom", "สีลม", "sala daeng", "ศาลาแดง", "sam yan", "si phraya", "สี่พระยา", "surawong", "สุรวงศ์", "bang rak", "บางรัก", "chong nonsi", "sapha taksin", "charoen krung"],
      label: "Silom · Sala Daeng · Si Phraya",
      focusLatLon: [13.7265, 100.5260]
    },
    "Sathon": {
      keywords: ["sathorn", "sathon", "สาทร", "chong nonsi", "ช่องนนทรี", "saint louis", "เซนต์หลุยส์", "suan phlu", "สวนพลู", "thung maha mek", "krung thon buri"],
      label: "Sathorn · Chong Nonsi · Suan Phlu",
      focusLatLon: [13.7190, 100.5340]
    },
    "Thon Buri": {
      keywords: ["wongwian yai", "วงเวียนใหญ่", "talat phlu", "ตลาดพลู", "pho nimit", "โพธิ์นิมิตร", "bukkhalo", "ดาวคะนอง", "dao khanong", "intha raphithak", "bang yi ruea"],
      label: "Wongwian Yai · Talat Phlu · Pho Nimit",
      focusLatLon: [13.7222, 100.4932]
    },
    "Bangkok Yai": {
      keywords: ["tha phra", "ท่าพระ", "wat arun", "วัดอรุณ", "itsarahap", "อิสรภาพ", "charan sanitwong", "จรัญสนิทวงศ์", "wang doem"],
      label: "Tha Phra · Wat Arun · Itsaraphap",
      focusLatLon: [13.7295, 100.4742]
    },
    "Khlong San": {
      keywords: ["iconsiam", "ไอคอนสยาม", "krung thon buri", "กรุงธนบุรี", "charoen nakhon", "เจริญนคร", "khlong san", "คลองสาน", "wongwian yai"],
      label: "Krung Thon Buri · Charoen Nakhon · IconSiam",
      focusLatLon: [13.7260, 100.5060]
    },
    "Phra Nakhon": {
      keywords: ["grand palace", "สนามหลวง", "sanam luang", "khao san", "ข้าวสาร", "pak khlong talat", "ปากคลองตลาด", "wang burapha", "sam yot", "สามยอด", "ratchadamnoen", "monument"],
      label: "Sanam Luang · Khao San · Sam Yot",
      focusLatLon: [13.7563, 100.4980]
    },
    "Samphanthawong": {
      keywords: ["yaowarat", "เยาวราช", "yaowaphanit", "เยาวพานิชย์", "song wat", "ทรงวาด", "chinatown", "wat mangkon", "วัดมังกร", "sampheng", "สำเพ็ง", "talat noi", "ตลาดน้อย", "hua lamphong"],
      label: "Yaowarat (Chinatown) · Yaowaphanit · Song Wat",
      focusLatLon: [13.7388, 100.5082]
    },
    "Khlong Toei": {
      keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "nana", "นานา", "phrom phong", "พร้อมพงษ์", "queen sirikit", "คลองเตย", "rama iv", "พระราม 4", "ekkamai", "เอกมัย", "phra khanong"],
      label: "Asok · Phrom Phong · Queen Sirikit · Rama IV",
      focusLatLon: [13.7230, 100.5600]
    },
    "Watthana": {
      keywords: ["sukhumvit", "สุขุมวิท", "asok", "อโศก", "thong lo", "ทองหล่อ", "ekkamai", "เอกมัย", "phrom phong", "พร้อมพงษ์", "nana", "นานา", "on nut", "pridi"],
      label: "Sukhumvit · Thong Lo · Ekkamai · Asok",
      focusLatLon: [13.7360, 100.5750]
    },
    "Ratchathewi": {
      keywords: ["victory monument", "อนุสาวรีย์ชัย", "pratunam", "ประตูน้ำ", "phaya thai", "พญาไท", "ratchathewi", "ราชเทวี", "makkasan", "มักกะสัน", "ratchaprarop"],
      label: "Victory Monument · Phaya Thai · Pratunam",
      focusLatLon: [13.7580, 100.5345]
    },
    "Phaya Thai": {
      keywords: ["ari", "อารีย์", "sanam pao", "สนามเป้า", "saphan khwai", "สะพานควาย", "phahonyothin", "พหลโยธิน"],
      label: "Ari · Sanam Pao · Saphan Khwai",
      focusLatLon: [13.7795, 100.5446]
    },
    "Chatuchak": {
      keywords: ["mo chit", "หมอชิต", "chatuchak", "จตุจักร", "lat phrao", "ลาดพร้าว", "kasetsart", "เกษตรศาสตร์", "bang sue", "บางซื่อ", "ratchayothin"],
      label: "Mo Chit · Chatuchak Park · Ha Yaek Lat Phrao",
      focusLatLon: [13.8025, 100.5538]
    },
    "Bang Sue": {
      keywords: ["krung thep aphiwat", "กรุงเทพอภิวัฒน์", "bang sue", "บางซื่อ", "tao poon", "เตาปูน", "bang son", "บางซ่อน", "wong sawang"],
      label: "Krung Thep Aphiwat · Tao Poon · Bang Sue",
      focusLatLon: [13.8060, 100.5310]
    },
    "Huai Khwang": {
      keywords: ["rama 9", "พระราม 9", "ratchada", "รัชดา", "huai khwang", "ห้วยขวาง", "sutthisan", "สุทธิสาร", "phetchaburi", "เพชรบุรี"],
      label: "Rama IX · Ratchadaphisek · Huai Khwang",
      focusLatLon: [13.7740, 100.5740]
    },
    "Din Daeng": {
      keywords: ["din daeng", "ดินแดง", "ratchada", "รัชดา", "cultural centre", "ศูนย์วัฒนธรรม", "vibhavadi"],
      label: "Thailand Cultural Centre · Ratchada",
      focusLatLon: [13.7650, 100.5620]
    },
    "Bang Khae": {
      keywords: ["bang khae", "บางแค", "lak song", "หลักสอง", "the mall bangkhae", "phetkasem", "เพชรเกษม", "phasi charoen"],
      label: "Bang Khae · MRT Lak Song · Phetkasem West",
      focusLatLon: [13.7130, 100.4080]
    },
    "Chom Thong": {
      keywords: ["wutthakat", "วุฒากาศ", "chom thong", "จอมทอง", "rama 2", "พระราม 2", "bang mod", "บางมด", "dao khanong"],
      label: "BTS Wutthakat · Bang Mod · Rama II",
      focusLatLon: [13.6940, 100.4640]
    },
    "Bang Na": {
      keywords: ["bang na", "บางนา", "bearing", "แบริ่ง", "udom suk", "อุดมสุข", "bitect", "ไบเทค", "central bangna"],
      label: "Bang Na · Udom Suk · BITEC · Bearing",
      focusLatLon: [13.6680, 100.6048]
    },
    "Phra Khanong": {
      keywords: ["on nut", "อ่อนนุช", "bang chak", "บางจาก", "punnawithi", "ปุณณวิถี", "sukhumvit 77"],
      label: "On Nut · Bang Chak · Punnawithi",
      focusLatLon: [13.6990, 100.6010]
    },
    "Bang Phlat": {
      keywords: ["pin klao", "ปิ่นเกล้า", "bang yi khan", "บางยี่ขัน", "sirindhorn", "สิรินธร", "bang phlat", "บางพลัด"],
      label: "Pin Klao · Sirindhorn · Bang Yi Khan",
      focusLatLon: [13.7780, 100.4860]
    },
    "Bangkok Noi": {
      keywords: ["siriraj", "ศิริราช", "thonburi station", "ไฟฉาย", "fai chai", "bang khun non", "บางขุนนนท์", "wang lang", "วังหลัง"],
      label: "Siriraj Hospital · Bang Khun Non · Fai Chai",
      focusLatLon: [13.7580, 100.4720]
    },
    "Don Mueang": {
      keywords: ["don mueang", "ดอนเมือง", "airport", "สนามบินดอนเมือง", "song prapha", "สรงประภา", "vibhavadi"],
      label: "Don Mueang Airport · SRT Red Line",
      focusLatLon: [13.9180, 100.5950]
    },
    "Lat Krabang": {
      keywords: ["lat krabang", "ลาดกระบัง", "suvarnabhumi", "สุวรรณภูมิ", "airport rail link", "kmitl", "พระจอมเกล้า"],
      label: "Lat Krabang · Airport Rail Link · KMITL",
      focusLatLon: [13.7280, 100.7480]
    }
  };

  const TRIP_STORY_META = {
    OD_03: {
      title: "Chidlom Skywalk Crossing",
      context: "Ground-level step-free detour around a single skywalk staircase."
    },
    OD_05: {
      title: "Rama IV Footbridge Overpass",
      context: "Pedestrian overpass stairs leave no mapped step-free crossing nearby."
    },
    OD_04: {
      title: "Ratchadamri / Lumphini West",
      context: "Short sidewalk detour to bypass curbside steps near the park entrance."
    },
    OD_06: {
      title: "Bang Wa → Wongwian Yai",
      context: "West Bangkok walking corridor detouring around 4 pedestrian overpasses."
    },
    OD_07: {
      title: "Hua Lamphong → Lumphini Park",
      context: "Rama IV corridor route avoiding 2 stair crossings."
    },
    OD_01: {
      title: "Lumphini Park (Sala Daeng → Sarasin Gate)",
      context: "Continuous step-free park pathway shared by walkers and wheelchair users."
    },
    OD_02: {
      title: "Lumphini Park (Ratchadamri → Rama IV Gate)",
      context: "Direct diagonal park path with zero stair barriers."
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

  function getDisplayScore(rawScore) {
    return Math.round(Number(rawScore) || 0);
  }

  function getTier(displayScore) {
    if (displayScore >= 60) {
      return {
        key: "better",
        label: "Better access",
        range: "60–75",
        fill: "#0369a1",
        stroke: "#0c4a6e",
        pillClass: "tier-better"
      };
    }
    if (displayScore >= 50) {
      return {
        key: "moderate",
        label: "Moderate",
        range: "50–59",
        fill: "#7dd3fc",
        stroke: "#0284c7",
        pillClass: "tier-moderate"
      };
    }
    if (displayScore >= 45) {
      return {
        key: "limited",
        label: "Limited",
        range: "45–49",
        fill: "#fbbf24",
        stroke: "#b45309",
        pillClass: "tier-limited"
      };
    }
    return {
      key: "major",
      label: "Major gaps",
      range: "<45",
      fill: "#be123c",
      stroke: "#881337",
      pillClass: "tier-major"
    };
  }

  function getMapDetailBadge(confidenceRaw) {
    const pct = Math.round(Number(confidenceRaw) || 0);
    if (pct >= 70) {
      return { label: `High map detail (${pct}%)`, cls: "detail-high" };
    }
    if (pct >= 45) {
      return { label: `Moderate map detail (${pct}%)`, cls: "detail-moderate" };
    }
    return { label: `Sparse map data — needs survey (${pct}%)`, cls: "detail-sparse" };
  }

  function formatMeters(meters) {
    const m = Number(meters) || 0;
    if (m < 1000) {
      return `${Math.round(m)} m`;
    }
    if (m < 10000) {
      return `~${(m / 1000).toFixed(1)} km`;
    }
    return `~${Math.round(m / 1000).toLocaleString("en-US")} km`;
  }

  function formatKm(kmVal) {
    const km = Number(kmVal) || 0;
    if (km < 1) {
      return `${Math.round(km * 1000)} m`;
    }
    if (km < 10) {
      return `~${km.toFixed(1)} km`;
    }
    return `~${Math.round(km).toLocaleString("en-US")} km`;
  }

  function formatRoundedTen(n) {
    return Math.round(Number(n) / 10) * 10;
  }

  function formatRoundedHundred(n) {
    return Math.round(Number(n) / 100) * 100;
  }

  function scrollToMap() {
    const el = document.getElementById("map-section");
    if (!el) return;
    el.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "start" });
  }

  // Normalize & precompute displayScore + tier once per district
  const districtFeatures = (DISTRICTS_GEOJSON.features || []).map((feat) => {
    const p = feat.properties || {};
    const displayScore = getDisplayScore(p.accessibility_score);
    const tier = getTier(displayScore);
    p._displayScore = displayScore;
    p._tier = tier;
    return feat;
  });

  // Compute tier counts from displayScore (single source of truth)
  const tierCounts = { ALL: districtFeatures.length, better: 0, moderate: 0, limited: 0, major: 0 };
  districtFeatures.forEach((f) => {
    tierCounts[f.properties._tier.key] += 1;
  });

  const countMap = {
    countAll: tierCounts.ALL,
    countBetter: tierCounts.better,
    countModerate: tierCounts.moderate,
    countLimited: tierCounts.limited,
    countMajor: tierCounts.major,
    legBetter: tierCounts.better,
    legModerate: tierCounts.moderate,
    legLimited: tierCounts.limited,
    legMajor: tierCounts.major
  };
  Object.entries(countMap).forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.textContent = String(val);
  });

  // Hydrate Hero & Findings dynamically from EVAL_SUMMARY
  (() => {
    const totalFootKm = formatRoundedTen(EVAL_SUMMARY.total_footway_length_km || 2940);
    const totalCrossings = formatRoundedHundred(EVAL_SUMMARY.total_crossings || 20200);
    const totalStairs = formatRoundedHundred(EVAL_SUMMARY.total_stair_segments || 2600);
    const wcKm = Math.round(Number(EVAL_SUMMARY.verified_wheelchair_km || 38));
    const bikeKm = formatRoundedTen(EVAL_SUMMARY.bicycle_shared_evidence_km || 520);
    const wcSharePct = ((Number(EVAL_SUMMARY.verified_wheelchair_km || 38.3) / Number(EVAL_SUMMARY.total_footway_length_km || 2940.72)) * 100).toFixed(1);
    const meanScore = getDisplayScore(EVAL_SUMMARY.mean_accessibility_score || 52.52);
    const medianScore = getDisplayScore(EVAL_SUMMARY.median_accessibility_score || 50.76);
    const scores = districtFeatures.map((f) => f.properties._displayScore);
    const minScore = scores.length ? Math.min(...scores) : 33;
    const maxScore = scores.length ? Math.max(...scores) : 75;

    const eyebrow = document.getElementById("heroEyebrow");
    if (eyebrow) eyebrow.textContent = `50 BANGKOK DISTRICTS · ~${totalFootKm.toLocaleString("en-US")} KM OF FOOTPATHS`;

    const lead = document.getElementById("heroLead");
    if (lead) {
      lead.textContent = `This audit covers ~${totalFootKm.toLocaleString("en-US")} km of footpaths, ~${totalCrossings.toLocaleString("en-US")} crossings, and ~${totalStairs.toLocaleString("en-US")} stairways across all 50 districts. Even the highest-scoring neighborhoods lack basic curb-ramp and width records.`;
    }

    const elWcKm = document.getElementById("findingWcKm");
    if (elWcKm) elWcKm.textContent = `${wcKm} km`;
    const elWcShare = document.getElementById("findingWcShare");
    if (elWcShare) elWcShare.textContent = `~${wcSharePct}% of footpaths`;
    const elWcDesc = document.getElementById("findingWcDesc");
    if (elWcDesc) elWcDesc.textContent = `Verified width, smooth surface, and step-free crossings. ~${bikeKm.toLocaleString("en-US")} km of bike & shared lanes are scored separately.`;

    const elMean = document.getElementById("findingMeanScore");
    if (elMean) elMean.textContent = `${meanScore} / 100`;
    const elRange = document.getElementById("findingScoreRange");
    if (elRange) elRange.textContent = `Median ${medianScore} · Range ${minScore}–${maxScore}`;
  })();

  // Hydrate Top 5 & Bottom 5 jump buttons
  const sortedByRank = [...districtFeatures].sort(
    (a, b) => Number(a.properties.accessibility_rank) - Number(b.properties.accessibility_rank)
  );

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
            <span class="rank-thai" lang="th">${esc(p.name)}</span>
          </span>
          <span class="tier-pill ${p._tier.pillClass} mono">${p._displayScore}</span>
        </button>
      `;
    }).join("");
  }

  renderRankButtons("topFiveList", sortedByRank.slice(0, 5));
  renderRankButtons("bottomFiveList", sortedByRank.slice(-5));

  // Initialize Leaflet Map
  const map = L.map("map", {
    center: DEFAULT_CENTER,
    zoom: DEFAULT_ZOOM,
    zoomControl: false,
    preferCanvas: true
  });

  const esriLightGroup = L.layerGroup([
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
      maxZoom: 16
    }),
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 16
    })
  ]);

  const esriDarkGroup = L.layerGroup([
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ",
      maxZoom: 16
    }),
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 16
    })
  ]);

  const esriSatGroup = L.layerGroup([
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics",
      maxZoom: 19
    })
  ]);

  const esriStreetGroup = L.layerGroup([
    L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}", {
      attribution: "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, TomTom, Esri Thailand",
      maxZoom: 19
    })
  ]);

  const basemaps = {
    esri_light: esriLightGroup,
    esri_dark: esriDarkGroup,
    esri_sat: esriSatGroup,
    esri_street: esriStreetGroup
  };

  let currentBasemapKey = "esri_light";
  let currentBasemap = basemaps.esri_light;
  currentBasemap.addTo(map);

  function switchBasemap(key) {
    if (!basemaps[key] || key === currentBasemapKey) return;
    map.removeLayer(currentBasemap);
    currentBasemapKey = key;
    currentBasemap = basemaps[key];
    currentBasemap.addTo(map);
  }

  document.querySelectorAll('input[name="basemap"]').forEach((radio) => {
    radio.addEventListener("change", (e) => {
      if (e.target.checked) switchBasemap(e.target.value);
    });
  });

  // Layer Groups
  const districtLayerGroup = L.layerGroup().addTo(map);
  const verifiedWCLayerGroup = L.layerGroup().addTo(map);
  const stairsLayerGroup = L.layerGroup();
  const cvGtLayerGroup = L.layerGroup().addTo(map);
  const bikeSharedLayerGroup = L.layerGroup();
  const walkableLayerGroup = L.layerGroup();
  const routesLayerGroup = L.layerGroup().addTo(map);
  const customRouteLayer = L.layerGroup().addTo(map);

  let selectedDistrictName = null;
  let activeTierFilter = "ALL";
  let lastTriggerEl = null;
  const districtFeatureMap = {};

  function getPolygonFillOpacity(isHoveredOrSelected, matchesFilter) {
    if (!matchesFilter) return 0.08;
    const z = map.getZoom();
    const base = z >= 15 ? 0.14 : z >= 13 ? 0.30 : 0.52;
    return isHoveredOrSelected ? Math.min(0.74, base + 0.22) : base;
  }

  function styleDistrictFeature(feat, isHovered = false) {
    const p = feat.properties;
    const isSel = selectedDistrictName === p.district_name_en;
    const matches = activeTierFilter === "ALL" || p._tier.key === activeTierFilter;
    return {
      fillColor: p._tier.fill,
      color: isSel || isHovered ? "#18181b" : p._tier.stroke,
      weight: isSel ? 2.6 : isHovered ? 2.2 : 1.15,
      opacity: matches ? 0.9 : 0.3,
      fillOpacity: getPolygonFillOpacity(isSel || isHovered, matches)
    };
  }

  const mapStatusPill = document.getElementById("mapStatusPill");
  function setStatusPill(text) {
    if (mapStatusPill) mapStatusPill.textContent = text;
  }

  const geojsonDistricts = L.geoJSON(DISTRICTS_GEOJSON, {
    style: (feat) => styleDistrictFeature(feat, false),
    onEachFeature: (feat, layer) => {
      const p = feat.properties;
      districtFeatureMap[p.district_name_en] = { feat, layer };

      layer.on("mouseover", () => {
        layer.setStyle(styleDistrictFeature(feat, true));
        setStatusPill(`#${p.accessibility_rank} ${p.district_name_en} · ${p._displayScore} / 100 · ${formatKm(p.footway_length_km)} footpaths`);
      });

      layer.on("mouseout", () => {
        layer.setStyle(styleDistrictFeature(feat, false));
      });

      layer.on("click", () => {
        selectDistrict(p.district_name_en, { panMap: false, openCard: true, triggerEl: null });
      });
    }
  }).addTo(districtLayerGroup);

  function refreshAllDistrictStyles() {
    geojsonDistricts.eachLayer((layer) => {
      if (layer.feature) {
        layer.setStyle(styleDistrictFeature(layer.feature, false));
      }
    });
  }

  map.on("zoomend", refreshAllDistrictStyles);

  // Verified Wheelchair Paths (Emerald)
  L.geoJSON(VERIFIED_WC_GEOJSON, {
    style: { color: "#059669", weight: 3.5, opacity: 0.95 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const widthText = p.width_m ? ` · ${Number(p.width_m).toFixed(1)} m wide` : "";
      const surf = p.surface ? ` · ${esc(String(p.surface).replace(/_/g, " "))}` : "";
      l.bindTooltip(
        `<strong>Verified wheelchair path</strong><div class="tip-sub">${esc(p.name || "Accessible footpath")}${esc(widthText)}${surf}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(verifiedWCLayerGroup);

  // Stair Barriers (Signal Red)
  L.geoJSON(STAIRS_GEOJSON, {
    style: { color: "#dc2626", weight: 3.5, opacity: 0.92 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const steps = p.step_count ? `${esc(p.step_count)} steps` : "Stairway";
      const rampText = p.ramp === "yes" && p.wheelchair === "yes" ? "Step-free ramp" : "No wheelchair ramp";
      l.bindTooltip(
        `<strong>Stairway barrier</strong><div class="tip-sub">${esc(p.name || "Pedestrian steps")} · ${steps} · ${rampText}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(stairsLayerGroup);

  // Field Audit Spots (Violet)
  L.geoJSON(CV_GT_GEOJSON, {
    pointToLayer: (feature, latlng) => L.circleMarker(latlng, {
      radius: 8,
      fillColor: "#7c3aed",
      color: "#ffffff",
      weight: 2,
      opacity: 1,
      fillOpacity: 0.95
    }),
    style: () => ({
      color: "#7c3aed",
      weight: 5,
      opacity: 0.95
    }),
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      const title = p.name_en || p.name || "Field audit spot";
      const widthText = p.width_m ? `${Number(p.width_m).toFixed(1)} m wide` : "Verified width";
      const curbText = p.kerb === "flush" ? "Flush paving" : p.kerb === "lowered" ? "Lowered curb" : "Verified curb";
      l.bindTooltip(
        `<strong>Field audit spot (Street View)</strong><div class="tip-sub">${esc(title)} · ${esc(widthText)} · ${esc(curbText)}</div><div class="tip-sub">${esc(p.notes || "")}</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(cvGtLayerGroup);

  // Bike & Shared Lanes (Burnt Orange dashed)
  L.geoJSON(BIKE_SHARED_GEOJSON, {
    style: { color: "#ea580c", weight: 2.5, dashArray: "6 5", opacity: 0.9 },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      l.bindTooltip(
        `<strong>Bike or shared lane</strong><div class="tip-sub">${esc(p.name || "Shared corridor")} · Scored separately from wheelchair access</div>`,
        { className: "bkk-tooltip", sticky: true }
      );
    }
  }).addTo(bikeSharedLayerGroup);

  // Lazy Unmapped Footpaths (Slate)
  let walkableRendered = false;
  let walkableLoading = false;

  function initWalkableLayer(geojsonData) {
    if (walkableRendered || !geojsonData) return;
    L.geoJSON(geojsonData, {
      style: { color: "#64748b", weight: 1.5, opacity: 0.65 },
      onEachFeature: (f, l) => {
        const p = f.properties || {};
        l.bindTooltip(
          `<strong>Unmapped footpath</strong><div class="tip-sub">${esc(p.name || "Sidewalk / path")} · Missing width or curb-ramp details</div>`,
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
    setStatusPill("Loading unmapped footpaths layer...");
    const s = document.createElement("script");
    s.src = "data/walkable_footways.js";
    s.onload = () => {
      walkableLoading = false;
      if (window.__WALKABLE_FW_DATA) {
        initWalkableLayer(window.__WALKABLE_FW_DATA);
        map.addLayer(walkableLayerGroup);
        updateLegendVisibility();
        setStatusPill("Unmapped footpaths layer loaded");
      }
    };
    s.onerror = () => {
      walkableLoading = false;
      const toggle = document.getElementById("toggleWalkable");
      if (toggle) toggle.checked = false;
      updateLegendVisibility();
      setStatusPill(
        window.location.protocol === "file:"
          ? "Unmapped footpaths require an HTTP server to load"
          : "Could not load unmapped footpaths layer"
      );
    };
    document.head.appendChild(s);
  }

  function updateLegendVisibility() {
    const legMap = {
      wc: document.getElementById("toggleVerifiedWC")?.checked,
      stairs: document.getElementById("toggleStairs")?.checked,
      audit: document.getElementById("toggleCvGt")?.checked,
      bike: document.getElementById("toggleBikeShared")?.checked,
      unmapped: document.getElementById("toggleWalkable")?.checked
    };
    Object.entries(legMap).forEach(([key, isOn]) => {
      const item = document.querySelector(`.legend-item[data-leg="${key}"]`);
      if (item) item.classList.toggle("is-hidden", !isOn);
    });
  }

  function bindOverlayToggle(id, group) {
    const el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("change", () => {
      if (el.checked) {
        map.addLayer(group);
      } else {
        map.removeLayer(group);
      }
      updateLegendVisibility();
    });
  }

  bindOverlayToggle("toggleVerifiedWC", verifiedWCLayerGroup);
  bindOverlayToggle("toggleStairs", stairsLayerGroup);
  bindOverlayToggle("toggleCvGt", cvGtLayerGroup);
  bindOverlayToggle("toggleBikeShared", bikeSharedLayerGroup);
  bindOverlayToggle("toggleDistricts", districtLayerGroup);

  const toggleWalkable = document.getElementById("toggleWalkable");
  if (toggleWalkable) {
    toggleWalkable.addEventListener("change", () => {
      if (toggleWalkable.checked) {
        ensureWalkableLayerLoaded();
      } else {
        map.removeLayer(walkableLayerGroup);
        updateLegendVisibility();
      }
    });
  }
  updateLegendVisibility();

  // Map Zoom & Reset Controls
  document.getElementById("btnZoomIn")?.addEventListener("click", () => map.zoomIn());
  document.getElementById("btnZoomOut")?.addEventListener("click", () => map.zoomOut());
  document.getElementById("btnResetMap")?.addEventListener("click", () => {
    map.setView(DEFAULT_CENTER, DEFAULT_ZOOM, { animate: !prefersReducedMotion });
    setStatusPill("Bangkok overview · 50 districts audited");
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
  });

  // District Drawer & Search/Filter
  const btnToggleDrawer = document.getElementById("btnToggleDrawer");
  const btnCloseDrawer = document.getElementById("btnCloseDrawer");
  const districtDrawer = document.getElementById("districtDrawer");
  const searchInput = document.getElementById("searchDistrict");
  const districtListEl = document.getElementById("districtList");

  function setDrawerOpen(open) {
    if (!districtDrawer || !btnToggleDrawer) return;
    districtDrawer.hidden = !open;
    btnToggleDrawer.setAttribute("aria-expanded", String(open));
  }

  btnToggleDrawer?.addEventListener("click", () => {
    setDrawerOpen(districtDrawer.hidden);
  });
  btnCloseDrawer?.addEventListener("click", () => {
    setDrawerOpen(false);
    btnToggleDrawer?.focus();
  });

  function getHubMatchForDistrict(nameEn, q) {
    if (!q) return null;
    const info = DISTRICT_HUBS_INDEX[nameEn];
    if (!info) return null;
    const hit = info.keywords.find((kw) => kw.toLowerCase().includes(q) || q.includes(kw.toLowerCase()));
    return hit ? info : null;
  }

  function renderDistrictList() {
    const q = (searchInput?.value || "").trim().toLowerCase();
    const filtered = sortedByRank.filter((f) => {
      const p = f.properties;
      const directMatch =
        String(p.district_name_en || "").toLowerCase().includes(q) ||
        String(p.name || "").toLowerCase().includes(q);
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const matchText = !q || directMatch || Boolean(hubMatch);
      const matchTier = activeTierFilter === "ALL" || p._tier.key === activeTierFilter;
      return matchText && matchTier;
    });

    const drawerCountText = document.getElementById("drawerCountText");
    if (drawerCountText) {
      drawerCountText.textContent = `Showing ${filtered.length} of ${sortedByRank.length} districts`;
    }

    if (!districtListEl) return;
    if (filtered.length === 0) {
      districtListEl.innerHTML = `
        <div class="d-empty">
          No district matched "<strong>${esc(q)}</strong>". Try Asok, Yaowarat, Bang Wa, Silom, or Lumphini.
        </div>
      `;
      return;
    }

    districtListEl.innerHTML = filtered.map((f) => {
      const p = f.properties;
      const hubMatch = getHubMatchForDistrict(p.district_name_en, q);
      const focusAttr = hubMatch && hubMatch.focusLatLon ? esc(JSON.stringify(hubMatch.focusLatLon)) : "";
      const isActive = selectedDistrictName === p.district_name_en;
      return `
        <button
          type="button"
          class="district-item${isActive ? " active" : ""}"
          data-name="${esc(p.district_name_en)}"
          data-focus="${focusAttr}"
          aria-pressed="${isActive ? "true" : "false"}"
        >
          <span class="d-item-left">
            <span class="tier-dot" style="background:${p._tier.fill};" aria-hidden="true"></span>
            <span class="d-item-text">
              <span class="d-item-name">#${esc(p.accessibility_rank)} ${esc(p.district_name_en)}</span>
              <span class="d-item-sub"><span lang="th">${esc(p.name)}</span> · ${esc(formatKm(p.footway_length_km))}</span>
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
    selectDistrict(btn.dataset.name, {
      panMap: true,
      customLatLon: focusVal,
      openCard: true,
      triggerEl: btn
    });
    if (window.innerWidth <= 767) {
      setDrawerOpen(false);
    }
  });

  searchInput?.addEventListener("input", () => {
    renderDistrictList();
    if (searchInput.value.trim().length > 0 && districtDrawer?.hidden) {
      setDrawerOpen(true);
    }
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

  // Slide-Over District Card
  const mapShell = document.getElementById("mapShell");
  const districtCard = document.getElementById("districtCard");
  const btnCloseDistrict = document.getElementById("btnCloseDistrict");
  const btnZoomDistrict = document.getElementById("btnZoomDistrict");

  function syncDistrictCardRole() {
    if (!districtCard) return;
    if (window.innerWidth <= 767) {
      districtCard.setAttribute("role", "dialog");
      districtCard.setAttribute("aria-modal", "false");
    } else {
      districtCard.setAttribute("role", "region");
      districtCard.removeAttribute("aria-modal");
    }
  }
  window.addEventListener("resize", syncDistrictCardRole);
  syncDistrictCardRole();

  function closeDistrictCard(restoreFocus = true) {
    if (!districtCard || districtCard.hidden) return;
    districtCard.hidden = true;
    mapShell?.classList.remove("has-card-open");
    if (restoreFocus && lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      lastTriggerEl.focus();
    }
    lastTriggerEl = null;
  }

  btnCloseDistrict?.addEventListener("click", () => closeDistrictCard(true));
  btnZoomDistrict?.addEventListener("click", () => {
    if (selectedDistrictName && districtFeatureMap[selectedDistrictName]) {
      map.fitBounds(districtFeatureMap[selectedDistrictName].layer.getBounds(), {
        maxZoom: 14,
        animate: !prefersReducedMotion
      });
    }
  });

  function renderDistrictCard(p) {
    document.getElementById("dcRankLine").textContent = `#${p.accessibility_rank} of 50 districts`;
    document.getElementById("dcTitle").textContent = p.district_name_en;
    document.getElementById("dcThai").textContent = p.name;

    const scorePill = document.getElementById("dcScorePill");
    scorePill.className = `tier-pill dc-score-pill mono ${p._tier.pillClass}`;
    scorePill.textContent = `${p._displayScore} / 100 · ${p._tier.label}`;

    const detailInfo = getMapDetailBadge(p.data_confidence_score);
    const detailBadge = document.getElementById("dcDetailBadge");
    detailBadge.className = `detail-badge ${detailInfo.cls}`;
    detailBadge.textContent = detailInfo.label;
    detailBadge.title = "How complete OpenStreetMap records are in this district — sparse data means missing records, not necessarily missing sidewalks";

    const sparseNoteEl = document.getElementById("dcSparseNote");
    if (sparseNoteEl) {
      const confPct = Math.round(Number(p.data_confidence_score) || 0);
      sparseNoteEl.classList.toggle("is-hidden", confPct >= 45);
    }

    const hubsEl = document.getElementById("dcHubs");
    const hubInfo = DISTRICT_HUBS_INDEX[p.district_name_en];
    if (hubInfo) {
      hubsEl.textContent = `Key areas: ${hubInfo.label}`;
      hubsEl.classList.remove("is-hidden");
    } else {
      hubsEl.classList.add("is-hidden");
    }

    const stats = [
      {
        label: "Footpaths",
        val: formatKm(p.footway_length_km),
        sub: `${Number(p.footway_segments || 0).toLocaleString("en-US")} segments`
      },
      {
        label: "Wheelchair-ready",
        val: formatKm(p.verified_wheelchair_km),
        sub: `${Number(p.verified_wheelchair_segments || 0).toLocaleString("en-US")} verified paths`
      },
      {
        label: "Crossings",
        val: `${Number(p.crossing_count || 0).toLocaleString("en-US")}`,
        sub: `${Number(p.signalized_crossings || 0)} with signals`
      },
      {
        label: "Stairways",
        val: `${Number(p.stair_segments || 0).toLocaleString("en-US")}`,
        sub: `${Number(p.ramped_stairs || 0)} with ramps`
      }
    ];

    document.getElementById("dcStatsGrid").innerHTML = stats.map((s) => `
      <div class="dc-stat-box">
        <span class="dc-stat-label">${esc(s.label)}</span>
        <span class="dc-stat-val mono">${esc(s.val)}</span>
        <span class="dc-stat-sub">${esc(s.sub)}</span>
      </div>
    `).join("");

    const subscores = [
      {
        id: "tip-continuity",
        label: "Step-free network (25%)",
        val: getDisplayScore(p.subscore_continuity),
        help: "How connected sidewalks stay when stairs and impassable barriers are removed."
      },
      {
        id: "tip-crossings",
        label: "Crossing safety (20%)",
        val: getDisplayScore(p.subscore_crossings),
        help: "Share of pedestrian crossings with traffic signals, crosswalks, curb ramps, and tactile paving."
      },
      {
        id: "tip-barriers",
        label: "Stair & obstacle freedom (20%)",
        val: getDisplayScore(p.subscore_barrier_free),
        help: "How few stairways without ramps and narrow obstacles block footpaths per kilometer."
      },
      {
        id: "tip-verified",
        label: "Confirmed wheelchair paths (20%)",
        val: getDisplayScore(p.subscore_verified_wheelchair),
        help: "Share of footpaths confirmed with smooth paving, 1.5 m+ width, or field audit evidence."
      },
      {
        id: "tip-coverage",
        label: "Sidewalk coverage (15%)",
        val: getDisplayScore(p.subscore_coverage),
        help: "Share of local roads with confirmed sidewalks and overall footpath density."
      }
    ];

    document.getElementById("dcSubscores").innerHTML = subscores.map((s) => {
      const pct = Math.min(100, Math.max(0, s.val));
      return `
        <div class="subscore-item">
          <div class="subscore-head">
            <span class="subscore-label-wrap">
              <span>${esc(s.label)}</span>
              <button
                type="button"
                class="btn-help-tip"
                aria-expanded="false"
                aria-controls="${esc(s.id)}"
                aria-label="Explain ${esc(s.label)}"
              >?</button>
            </span>
            <strong class="mono">${s.val} / 100</strong>
          </div>
          <div class="subscore-track" aria-hidden="true">
            <div class="subscore-fill" style="width:${pct}%;background:${p._tier.fill};"></div>
          </div>
          <div class="subscore-tip-box" id="${esc(s.id)}" role="region" hidden>${esc(s.help)}</div>
        </div>
      `;
    }).join("");

    const auditNoteEl = document.getElementById("dcAuditNote");
    const districtAudits = (CV_GT_GEOJSON.features || []).filter(
      (f) => f.properties && f.properties.district_name_en === p.district_name_en
    );
    if (districtAudits.length > 0) {
      const names = districtAudits.map((f) => f.properties.name_en || f.properties.name).join(" and ");
      auditNoteEl.innerHTML = `<strong>Field audit verified:</strong> Street View inspections confirmed accessible paving on ${esc(names)}.`;
      auditNoteEl.classList.remove("is-hidden");
    } else {
      auditNoteEl.classList.add("is-hidden");
    }
  }

  document.getElementById("dcSubscores")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".btn-help-tip");
    if (!btn) return;
    const tipId = btn.getAttribute("aria-controls");
    const tipBox = tipId ? document.getElementById(tipId) : null;
    if (!tipBox) return;
    const willOpen = tipBox.hidden;
    tipBox.hidden = !willOpen;
    btn.setAttribute("aria-expanded", String(willOpen));
  });

  function selectDistrict(nameEn, opts = {}) {
    const { panMap = false, customLatLon = null, customZoom = 15, openCard = true, triggerEl = null } = opts;
    const entry = districtFeatureMap[nameEn];
    if (!entry) return;

    selectedDistrictName = nameEn;
    if (triggerEl) lastTriggerEl = triggerEl;

    const p = entry.feat.properties;
    renderDistrictCard(p);
    if (openCard && districtCard) {
      districtCard.hidden = false;
      mapShell?.classList.add("has-card-open");
    }

    setStatusPill(`#${p.accessibility_rank} ${p.district_name_en} · ${p._displayScore} / 100 · ${formatKm(p.footway_length_km)} footpaths`);
    renderDistrictList();
    refreshAllDistrictStyles();

    if (panMap) {
      if (customLatLon) {
        map.setView(customLatLon, customZoom, { animate: !prefersReducedMotion });
      } else {
        map.fitBounds(entry.layer.getBounds(), { maxZoom: 14, animate: !prefersReducedMotion });
      }
    }
  }

  // Top 5 / Bottom 5 Jump Buttons
  document.getElementById("rankings")?.addEventListener("click", (e) => {
    const btn = e.target.closest(".rank-row[data-district]");
    if (!btn) return;
    selectDistrict(btn.dataset.district, { panMap: true, openCard: true, triggerEl: btn });
    scrollToMap();
  });

  // Keyboard Escape handler for popovers, tooltips, drawer, and district card
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (layersPopover && !layersPopover.hidden) {
      setLayersOpen(false);
      btnLayers?.focus();
      return;
    }
    const openTip = document.querySelector(".subscore-tip-box:not([hidden])");
    if (openTip) {
      openTip.hidden = true;
      const tipBtn = document.querySelector(`.btn-help-tip[aria-controls="${openTip.id}"]`);
      if (tipBtn) {
        tipBtn.setAttribute("aria-expanded", "false");
        tipBtn.focus();
      }
      return;
    }
    if (districtDrawer && !districtDrawer.hidden) {
      setDrawerOpen(false);
      btnToggleDrawer?.focus();
      return;
    }
    if (districtCard && !districtCard.hidden) {
      closeDistrictCard(true);
    }
  });

  // Real-World Trip Cards & Route Plotting
  const btnClearActiveRoute = document.getElementById("btnClearActiveRoute");
  let activeRouteId = null;

  function setRouteLegendVisible(show) {
    ["route-foot", "route-wc"].forEach((k) => {
      const el = document.querySelector(`.legend-item[data-leg="${k}"]`);
      if (el) el.classList.toggle("is-hidden", !show);
    });
    if (btnClearActiveRoute) {
      btnClearActiveRoute.classList.toggle("is-hidden", !show);
    }
  }

  function clearActiveTripRoute() {
    routesLayerGroup.clearLayers();
    activeRouteId = null;
    setRouteLegendVisible(false);
    document.querySelectorAll(".trip-card").forEach((c) => c.classList.remove("active"));
  }

  btnClearActiveRoute?.addEventListener("click", clearActiveTripRoute);

  function showTripOnMap(routeObj) {
    if (!routeObj) return;
    routesLayerGroup.clearLayers();
    activeRouteId = routeObj.od_id;
    const latlngs = [];

    const amb = routeObj.ambulatory;
    const wc = routeObj.wheelchair;

    if (amb && amb.coords_segments) {
      amb.coords_segments.forEach((seg) => {
        L.polyline(seg, {
          color: "#334155",
          weight: 3.5,
          dashArray: "7 5",
          opacity: 0.9
        })
          .bindTooltip(
            `<strong>On foot route</strong><div class="tip-sub">${esc(formatMeters(amb.distance_m))} · ${esc(amb.stairs_traversed || 0)} stairway(s)</div>`,
            { className: "bkk-tooltip" }
          )
          .addTo(routesLayerGroup);
        seg.forEach((pt) => latlngs.push(pt));
      });
    }

    if (wc && wc.coords_segments) {
      wc.coords_segments.forEach((seg) => {
        L.polyline(seg, { color: "#ffffff", weight: 7, opacity: 0.95 }).addTo(routesLayerGroup);
        L.polyline(seg, { color: "#059669", weight: 4.5, opacity: 0.98 })
          .bindTooltip(
            `<strong>Wheelchair route</strong><div class="tip-sub">${esc(formatMeters(wc.distance_m))} · Step-free</div>`,
            { className: "bkk-tooltip" }
          )
          .addTo(routesLayerGroup);
        seg.forEach((pt) => latlngs.push(pt));
      });
    }

    if (routeObj.origin_latlon) {
      L.circleMarker(routeObj.origin_latlon, {
        radius: 7,
        color: "#ffffff",
        weight: 2,
        fillColor: "#0369a1",
        fillOpacity: 1
      })
        .bindTooltip("<strong>Trip start</strong>", { className: "bkk-tooltip" })
        .addTo(routesLayerGroup);
      latlngs.push(routeObj.origin_latlon);
    }

    if (routeObj.dest_latlon) {
      L.circleMarker(routeObj.dest_latlon, {
        radius: 7,
        color: "#ffffff",
        weight: 2,
        fillColor: "#be123c",
        fillOpacity: 1
      })
        .bindTooltip("<strong>Destination</strong>", { className: "bkk-tooltip" })
        .addTo(routesLayerGroup);
      latlngs.push(routeObj.dest_latlon);
    }

    setRouteLegendVisible(true);
    document.querySelectorAll(".trip-card").forEach((c) => {
      c.classList.toggle("active", c.dataset.odId === routeObj.od_id);
    });

    if (latlngs.length > 0) {
      map.fitBounds(L.latLngBounds(latlngs), {
        padding: [48, 48],
        maxZoom: 17,
        animate: !prefersReducedMotion
      });
    }

    const meta = TRIP_STORY_META[routeObj.od_id] || { title: routeObj.name };
    setStatusPill(`Trip: ${meta.title}`);
    scrollToMap();
  }

  function renderTripCards() {
    const grid = document.getElementById("tripsGrid");
    if (!grid) return;

    const ordered = [...(OD_ROUTES || [])].sort((a, b) => {
      const ia = TRIP_ORDER.indexOf(a.od_id);
      const ib = TRIP_ORDER.indexOf(b.od_id);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });

    grid.innerHTML = ordered.map((r) => {
      const meta = TRIP_STORY_META[r.od_id] || { title: r.name || r.od_id, context: "" };
      const amb = r.ambulatory;
      const wc = r.wheelchair;
      const wcReachable = Boolean(r.reachable_wheelchair && wc);
      const stairs = Number(amb?.stairs_traversed || 0);
      const avoided = Number(r.stairs_avoided || 0);

      let badgeHtml = `<span class="trip-impact-badge impact-stepfree">Step-free</span>`;
      if (!wcReachable) {
        badgeHtml = `<span class="trip-impact-badge impact-blocked">Blocked</span>`;
      } else if (r.detour_ratio && r.detour_ratio > 1.005) {
        const ratioLabel = r.detour_ratio >= 10
          ? `${Math.round(r.detour_ratio)}x longer`
          : r.detour_ratio >= 1.5
            ? `${r.detour_ratio.toFixed(1)}x longer`
            : `Avoids ${avoided} stairs`;
        const extraLabel = formatMeters(r.detour_extra_m || 0);
        badgeHtml = `<span class="trip-impact-badge impact-detour">${esc(ratioLabel)} (+${esc(extraLabel)})</span>`;
      }

      const ambVal = amb ? formatMeters(amb.distance_m) : "N/A";
      const ambNote = stairs === 0 ? "0 stairways" : `${stairs} ${stairs === 1 ? "stairway" : "stairways"}`;
      const wcVal = wcReachable ? formatMeters(wc.distance_m) : "Blocked";
      const wcNote = wcReachable
        ? (avoided > 0 ? `Step-free bypass (avoids ${avoided})` : "Step-free path")
        : "No step-free crossing nearby";

      return `
        <article class="trip-card" data-od-id="${esc(r.od_id)}">
          <div>
            <div class="trip-card-head">
              <h3 class="trip-title">${esc(meta.title)}</h3>
              ${badgeHtml}
            </div>
            <div class="trip-compare" style="margin-top:12px;">
              <div class="trip-mode-box">
                <span class="trip-mode-label">On foot</span>
                <span class="trip-mode-val mono">${esc(ambVal)}</span>
                <span class="trip-mode-note">${esc(ambNote)}</span>
              </div>
              <div class="trip-mode-box">
                <span class="trip-mode-label">In a wheelchair</span>
                <span class="trip-mode-val mono ${wcReachable ? "is-wc" : "is-blocked"}">${esc(wcVal)}</span>
                <span class="trip-mode-note">${esc(wcNote)}</span>
              </div>
            </div>
          </div>
          <div class="trip-footer">
            <p class="trip-context">${esc(meta.context)}</p>
            <button type="button" class="btn-secondary btn-show-trip" data-od-id="${esc(r.od_id)}">Show on map</button>
          </div>
        </article>
      `;
    }).join("");

    grid.addEventListener("click", (e) => {
      const btn = e.target.closest(".btn-show-trip[data-od-id]");
      if (!btn) return;
      const routeObj = ordered.find((item) => item.od_id === btn.dataset.odId);
      if (routeObj) showTripOnMap(routeObj);
    });
  }
  renderTripCards();

  // Zero-404 Local Routing Guard: probe /api/health ONLY on localhost / 127.0.0.1
  const isLocalHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
  const localRoutingBar = document.getElementById("localRoutingBar");
  const tripsStatusNote = document.getElementById("tripsStatusNote");
  const customRouteResult = document.getElementById("customRouteResult");
  const btnPickRouteMode = document.getElementById("btnPickRouteMode");
  const btnClearCustomRoute = document.getElementById("btnClearCustomRoute");

  let pickMode = false;
  let pickPoints = [];

  if (isLocalHost) {
    fetch("/api/health", { cache: "no-store" })
      .then((resp) => (resp.ok ? resp.json() : null))
      .then((data) => {
        if (data && data.status === "ok") {
          localRoutingBar?.classList.remove("is-hidden");
          if (tripsStatusNote) {
            tripsStatusNote.textContent = "Showing 7 pre-computed Bangkok trips, or pick any custom start and end point on the map.";
          }
        }
      })
      .catch(() => {
        // Ignore silently when local server has no API
      });
  }

  btnPickRouteMode?.addEventListener("click", () => {
    pickMode = true;
    pickPoints = [];
    customRouteLayer.clearLayers();
    btnClearCustomRoute?.classList.remove("is-hidden");
    if (customRouteResult) {
      customRouteResult.classList.remove("is-hidden");
      customRouteResult.textContent = "Step 1 of 2: Click a starting point on the map above.";
    }
    scrollToMap();
  });

  btnClearCustomRoute?.addEventListener("click", () => {
    pickMode = false;
    pickPoints = [];
    customRouteLayer.clearLayers();
    btnClearCustomRoute?.classList.add("is-hidden");
    customRouteResult?.classList.add("is-hidden");
  });

  map.on("click", async (ev) => {
    if (!pickMode) return;
    const lat = Number(ev.latlng.lat.toFixed(6));
    const lon = Number(ev.latlng.lng.toFixed(6));
    pickPoints.push([lat, lon]);
    L.circleMarker([lat, lon], {
      radius: 7,
      color: "#ffffff",
      weight: 2,
      fillColor: pickPoints.length === 1 ? "#0369a1" : "#be123c",
      fillOpacity: 1
    })
      .bindTooltip(pickPoints.length === 1 ? "Custom start" : "Custom destination", { className: "bkk-tooltip" })
      .addTo(customRouteLayer);

    if (pickPoints.length === 1) {
      if (customRouteResult) customRouteResult.textContent = "Step 2 of 2: Click a destination on the map.";
      return;
    }

    pickMode = false;
    if (customRouteResult) customRouteResult.textContent = "Computing shortest walking and wheelchair routes...";
    const [o, d] = pickPoints;
    try {
      const resp = await fetch(`/api/route?orig=${o[0]},${o[1]}&dest=${d[0]},${d[1]}`);
      const r = await resp.json();
      if (!resp.ok) throw new Error(r.error || "Routing error");

      if (r.ambulatory && r.ambulatory.coords_segments) {
        r.ambulatory.coords_segments.forEach((seg) => {
          L.polyline(seg, { color: "#334155", weight: 3.5, dashArray: "7 5", opacity: 0.9 }).addTo(customRouteLayer);
        });
      }
      if (r.wheelchair && r.wheelchair.coords_segments) {
        r.wheelchair.coords_segments.forEach((seg) => {
          L.polyline(seg, { color: "#ffffff", weight: 7, opacity: 0.95 }).addTo(customRouteLayer);
          L.polyline(seg, { color: "#059669", weight: 4.5, opacity: 0.98 }).addTo(customRouteLayer);
        });
      }
      const ambText = r.reachable_ambulatory && r.ambulatory
        ? `${formatMeters(r.ambulatory.distance_m)} (${r.ambulatory.stairs_traversed || 0} stairs)`
        : "Unreachable";
      const wcText = r.reachable_wheelchair && r.wheelchair
        ? `${formatMeters(r.wheelchair.distance_m)} (step-free)`
        : "Blocked";
      if (customRouteResult) {
        customRouteResult.innerHTML = `<strong>Custom route:</strong> On foot <span class="mono">${esc(ambText)}</span> · In a wheelchair <span class="mono">${esc(wcText)}</span>`;
      }
    } catch (err) {
      if (customRouteResult) {
        customRouteResult.textContent = `Could not compute route: ${err.message}`;
      }
    }
  });

  // Semantic HTML/SVG Charts (#what-maps-miss)
  (() => {
    const miss = ERROR_AUDIT.attribute_missingness_pct || {};
    const missRows = [
      {
        label: "Crossings lacking curb-ramp info",
        pct: Math.round(Number(miss.crossing_kerb_unknown_pct ?? 100)),
        color: "#be123c"
      },
      {
        label: "Crossings lacking tactile paving",
        pct: Math.round(Number(miss.crossing_tactile_unknown_pct ?? 99)),
        color: "#be123c"
      },
      {
        label: "Footpaths lacking width records",
        pct: Math.round(Number(miss.footway_width_unknown_pct ?? 98)),
        color: "#0369a1"
      },
      {
        label: "Stairways lacking ramp info",
        pct: Math.round(Number(miss.stairs_ramp_unknown_pct ?? 89)),
        color: "#0369a1"
      },
      {
        label: "Footpaths lacking surface info",
        pct: Math.round(Number(miss.footway_surface_unknown_pct ?? 67)),
        color: "#64748b"
      },
      {
        label: "Roads lacking sidewalk info",
        pct: Math.round(Number(miss.road_sidewalk_unknown_pct ?? 33)),
        color: "#64748b"
      }
    ];

    const missEl = document.getElementById("missingnessBars");
    if (missEl) {
      missEl.innerHTML = missRows.map((row) => `
        <div class="bar-row">
          <div class="bar-row-head">
            <dt>${esc(row.label)}</dt>
            <dd class="mono">~${row.pct}%</dd>
          </div>
          <div class="bar-track" aria-hidden="true">
            <div class="bar-fill" style="width:${Math.min(100, Math.max(0, row.pct))}%;background:${row.color};"></div>
          </div>
        </div>
      `).join("");
    }

    const totalKm = Number(EVAL_SUMMARY.total_footway_length_km || 2940.72);
    const wcKm = Number(EVAL_SUMMARY.verified_wheelchair_km || 38.3);
    const bikeKm = Number(EVAL_SUMMARY.bicycle_shared_evidence_km || 521.05);
    const unmappedKm = Math.max(0, totalKm - wcKm - bikeKm);

    const wcPct = ((wcKm / totalKm) * 100).toFixed(1);
    const bikePct = Math.round((bikeKm / totalKm) * 100);
    const unmappedPct = Math.round((unmappedKm / totalKm) * 100);

    const evRows = [
      {
        label: "Confirmed wheelchair-ready",
        valText: `${Math.round(wcKm)} km (~${wcPct}%)`,
        pct: Math.max(2, (wcKm / totalKm) * 100),
        color: "#059669"
      },
      {
        label: "Bike & shared lanes (scored separately)",
        valText: `~${formatRoundedTen(bikeKm)} km (~${bikePct}%)`,
        pct: (bikeKm / totalKm) * 100,
        color: "#ea580c"
      },
      {
        label: "Unmapped footpaths (missing details)",
        valText: `~${formatRoundedTen(unmappedKm).toLocaleString("en-US")} km (~${unmappedPct}%)`,
        pct: (unmappedKm / totalKm) * 100,
        color: "#64748b"
      }
    ];

    const evEl = document.getElementById("evidenceBars");
    if (evEl) {
      evEl.innerHTML = evRows.map((row) => `
        <div class="bar-row">
          <div class="bar-row-head">
            <dt>${esc(row.label)}</dt>
            <dd class="mono">${esc(row.valText)}</dd>
          </div>
          <div class="bar-track" aria-hidden="true">
            <div class="bar-fill" style="width:${Math.min(100, row.pct).toFixed(1)}%;background:${row.color};"></div>
          </div>
        </div>
      `).join("");
    }

    const thawi = districtFeatures.find((f) => f.properties.district_name_en === "Thawi Watthana");
    const bikeCalloutText = document.getElementById("bikeCalloutText");
    if (thawi && bikeCalloutText) {
      const bikeScore = getDisplayScore(thawi.properties.bicycle_mobility_score);
      const wcScore = thawi.properties._displayScore;
      bikeCalloutText.textContent = `In Thawi Watthana, extensive bike lanes give it a cycling score of ${bikeScore} / 100, while its wheelchair score is ${wcScore} / 100. Paint-only bike lanes and stair bike channels never count as wheelchair-ready.`;
    }
  })();

  // Chinatown Street View Audit Spotlight
  (() => {
    const spotlightItems = document.getElementById("spotlightItems");
    const audits = (CV_GT_GEOJSON.features || []).map((f) => f.properties || {});
    if (spotlightItems && audits.length > 0) {
      spotlightItems.innerHTML = audits.map((p) => {
        const curbDesc = p.kerb === "flush" ? "flush granite paving" : "lowered curbs";
        const widthDesc = p.width_m ? `${parseFloat(Number(p.width_m).toFixed(2))} m wide` : "Verified width";
        return `
          <div class="spotlight-item">
            <div class="spotlight-item-name">${esc(p.name_en || p.name)} <span lang="th" class="rank-thai">${esc(p.name || "")}</span></div>
            <div class="spotlight-item-meta">${esc(widthDesc)} · ${esc(curbDesc)}</div>
            <p class="spotlight-item-notes">${esc(p.notes || "")}</p>
          </div>
        `;
      }).join("");
    }

    document.getElementById("btnViewSpotlight")?.addEventListener("click", (e) => {
      const toggleAudit = document.getElementById("toggleCvGt");
      if (toggleAudit && !toggleAudit.checked) {
        toggleAudit.checked = true;
        map.addLayer(cvGtLayerGroup);
        updateLegendVisibility();
      }
      selectDistrict("Samphanthawong", {
        panMap: true,
        customLatLon: [13.7388, 100.5082],
        customZoom: 16,
        openCard: true,
        triggerEl: e.currentTarget
      });
      scrollToMap();
    });
  })();

  // Initial District Drawer render (card stays closed by default so map breathes)
  renderDistrictList();
})();
