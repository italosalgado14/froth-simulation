"""
download_hdri.py
----------------
Downloads a free HDRI from Poly Haven for use as environment lighting.

Usage:
  uv run python tools/download_hdri.py [--name NAME] [--resolution 1k|2k|4k]

The HDRI is saved to config/hdri/ and the config is NOT auto-updated.
After downloading, set the path in config/dataset_config.json:

  "hdri": {
    "path": "config/hdri/industrial_workshop_foundry_1k.exr",
    "strength": 0.12,
    "rotation": 0
  }

Recommended HDRIs for industrial flotation cell scenes:
  - industrial_workshop_foundry  (default — warm industrial interior)
  - machine_shop_02              (metallic factory floor)
  - small_empty_room_3           (neutral enclosed space)
  - kloppenheim_06               (overcast outdoor — neutral grey sky)
"""

import argparse
import os
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HDRI_DIR = PROJECT_ROOT / "config" / "hdri"

POLYHAVEN_URL = "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/{resolution}/{name}_{resolution}.exr"


def download_hdri(name: str = "industrial_workshop_foundry", resolution: str = "1k"):
    HDRI_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{name}_{resolution}.exr"
    out_path = HDRI_DIR / filename

    if out_path.exists():
        print(f"Already exists: {out_path}")
        return str(out_path)

    url = POLYHAVEN_URL.format(name=name, resolution=resolution)
    print(f"Downloading: {url}")
    print(f"Saving to:   {out_path}")

    urllib.request.urlretrieve(url, str(out_path))
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(f"Done ({size_mb:.1f} MB)")
    print(f"\nAdd to config/dataset_config.json:")
    print(f'  "hdri": {{"path": "config/hdri/{filename}", "strength": 0.12, "rotation": 0}}')
    return str(out_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download HDRI from Poly Haven")
    parser.add_argument("--name", default="industrial_workshop_foundry",
                        help="HDRI name on Poly Haven (default: industrial_workshop_foundry)")
    parser.add_argument("--resolution", default="1k", choices=["1k", "2k", "4k"],
                        help="Resolution (default: 1k)")
    args = parser.parse_args()
    download_hdri(args.name, args.resolution)
