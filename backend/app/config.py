import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path(os.getenv("PROJECT_ROOT", BACKEND_DIR.parent))
DATA_DIR = Path(os.getenv("DATA_DIR") or (PROJECT_ROOT / "data" / "processed"))
DEMO_DIR = Path(os.getenv("DEMO_DIR") or (PROJECT_ROOT / "data" / "demo"))
KNOWLEDGE_DIR = Path(os.getenv("KNOWLEDGE_DIR") or (BACKEND_DIR / "knowledge"))
METRIC_CRS = "EPSG:28191"
DISPLAY_CRS = "EPSG:4326"
