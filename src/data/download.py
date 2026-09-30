"""
OSM Data Download Module for Bangkok Sidewalk Accessibility Intelligence.

Downloads OpenStreetMap pedestrian infrastructure, road network, and administrative
boundaries for the Lumphini pilot area using the Overpass API.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
import yaml
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

DEFAULT_CONFIG_PATH = Path("configs/config.yaml")

DEFAULT_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

DEFAULT_USER_AGENT = (
    "BangkokSidewalkAccessibility/0.2 (academic research project; contact: finn23982@gmail.com)"
)


class OverpassClient:
    """Client for executing Overpass QL queries with failover and retries."""

    def __init__(
        self,
        endpoints: Optional[List[str]] = None,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: int = 120,
        max_retries: int = 3,
        retry_backoff_seconds: int = 5,
    ) -> None:
        self.endpoints = endpoints or DEFAULT_ENDPOINTS
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def query(self, query_str: str) -> Dict[str, Any]:
        """Execute query across configured Overpass endpoints with retries."""
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "application/json",
        }

        last_error: Optional[Exception] = None

        for endpoint in self.endpoints:
            for attempt in range(1, self.max_retries + 1):
                try:
                    logger.info("Sending Overpass query to %s (attempt %d/%d)", endpoint, attempt, self.max_retries)
                    response = requests.post(
                        endpoint,
                        data={"data": query_str},
                        headers=headers,
                        timeout=self.timeout,
                    )

                    if response.status_code == 200:
                        data = response.json()
                        logger.info(
                            "Overpass query succeeded. Received %d elements.",
                            len(data.get("elements", [])),
                        )
                        return data
                    elif response.status_code in (429, 504, 502, 503):
                        logger.warning(
                            "Endpoint %s returned HTTP %d: %s. Backing off for %d seconds...",
                            endpoint,
                            response.status_code,
                            response.text[:120],
                            self.retry_backoff_seconds * attempt,
                        )
                        time.sleep(self.retry_backoff_seconds * attempt)
                    else:
                        logger.error(
                            "Endpoint %s failed with status %d: %s",
                            endpoint,
                            response.status_code,
                            response.text[:200],
                        )
                        break

                except requests.RequestException as exc:
                    logger.warning("Network error contacting %s: %s", endpoint, exc)
                    last_error = exc
                    time.sleep(self.retry_backoff_seconds * attempt)

        raise RuntimeError(
            f"All Overpass endpoints failed. Last error encountered: {last_error}"
        )


def build_boundary_query(relation_id: int = 3320984) -> str:
    """Construct Overpass query for administrative boundary with full geometry."""
    return f"""[out:json][timeout:90];
rel({relation_id});
out geom;
"""


def build_pedestrian_network_query(relation_id: int = 3320984) -> str:
    """
    Construct Overpass query for pedestrian infrastructure within Lumphini.

    Captures:
    1. Footways, sidewalks, pedestrian plazas, living streets, paths
    2. Stairs / steps (critical barrier target)
    3. Crossings (points and lines)
    4. Kerb nodes / transitions
    5. Road segments (primary, secondary, tertiary, residential, service)
       with sidewalk / lane / maxspeed attributes
    """
    return f"""[out:json][timeout:120];
rel({relation_id});
map_to_area -> .lumphini;
(
  // Dedicated pedestrian network
  way["highway"="footway"](area.lumphini);
  way["highway"="pedestrian"](area.lumphini);
  way["highway"="path"](area.lumphini);
  way["highway"="steps"](area.lumphini);
  way["highway"="living_street"](area.lumphini);
  
  // Pedestrian crossings
  node["highway"="crossing"](area.lumphini);
  node["crossing"](area.lumphini);
  way["footway"="crossing"](area.lumphini);
  
  // Curb and transition nodes
  node["kerb"](area.lumphini);
  node["tactile_paving"](area.lumphini);
  node["barrier"](area.lumphini);

  // Vehicular roads with possible sidewalk / crossing attributes
  way["highway"="primary"](area.lumphini);
  way["highway"="secondary"](area.lumphini);
  way["highway"="tertiary"](area.lumphini);
  way["highway"="residential"](area.lumphini);
  way["highway"="service"](area.lumphini);
  way["highway"="unclassified"](area.lumphini);
);
out geom;
"""


def save_raw_osm(
    raw_data: Dict[str, Any],
    query_str: str,
    output_path: Path,
    description: str,
) -> Path:
    """Save raw OSM query results along with comprehensive audit metadata."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "metadata": {
            "project": "Bangkok Sidewalk Accessibility Intelligence",
            "phase": "Phase 2 MVP - Lumphini Pilot",
            "download_timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "source": "OpenStreetMap via Overpass API",
            "license": "Open Database License (ODbL) 1.0 (https://opendatacommons.org/licenses/odbl/)",
            "copyright": "© OpenStreetMap contributors",
            "description": description,
            "element_count": len(raw_data.get("elements", [])),
            "osm3s_meta": raw_data.get("osm3s", {}),
            "query": query_str,
        },
        "data": raw_data,
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    logger.info("Saved raw OSM payload to %s (%d elements)", output_path, len(raw_data.get("elements", [])))
    return output_path


def download_lumphini_osm(
    config_path: Path = DEFAULT_CONFIG_PATH,
) -> Dict[str, Path]:
    """Execute download pipeline for Lumphini boundary and pedestrian network."""
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
    else:
        config = {}

    overpass_cfg = config.get("overpass", {})
    client = OverpassClient(
        endpoints=overpass_cfg.get("endpoints", DEFAULT_ENDPOINTS),
        user_agent=overpass_cfg.get("user_agent", DEFAULT_USER_AGENT),
        timeout=overpass_cfg.get("timeout", 120),
        max_retries=overpass_cfg.get("max_retries", 3),
        retry_backoff_seconds=overpass_cfg.get("retry_backoff_seconds", 5),
    )

    relation_id = config.get("pilot_area", {}).get("osm_relation_id", 3320984)
    raw_osm_dir = Path(config.get("paths", {}).get("raw_osm_dir", "data/raw/osm"))

    # 1. Download boundary
    boundary_query = build_boundary_query(relation_id)
    logger.info("Downloading Lumphini subdistrict administrative boundary (relation %d)...", relation_id)
    boundary_raw = client.query(boundary_query)
    boundary_file = save_raw_osm(
        raw_data=boundary_raw,
        query_str=boundary_query,
        output_path=raw_osm_dir / "lumphini_boundary_raw.json",
        description="Lumphini subdistrict (Khwaeng Lumphini) administrative boundary polygon",
    )

    # 2. Download pedestrian network & road infrastructure
    network_query = build_pedestrian_network_query(relation_id)
    logger.info("Downloading Lumphini pedestrian network and road infrastructure...")
    network_raw = client.query(network_query)
    network_file = save_raw_osm(
        raw_data=network_raw,
        query_str=network_query,
        output_path=raw_osm_dir / "lumphini_pedestrian_network_raw.json",
        description="Lumphini pedestrian pathways, sidewalks, steps, crossings, and roads",
    )

    return {
        "boundary_raw": boundary_file,
        "network_raw": network_file,
    }


if __name__ == "__main__":
    download_lumphini_osm()
