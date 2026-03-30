"""
make_video.py
-------------
Assembles rendered PNG frames into an MP4 video.

Usage:
  uv run python tools/make_video.py [--fps N] [--out path/to/video.mp4]

Reads frames from:  dataset/images_png/frame_XXXXX.png
Writes video to:    dataset/preview.mp4  (default)
"""

import subprocess
import argparse
import os
import sys
import glob

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fps",  type=int, default=5,
                        help="Frames per second (default 5)")
    parser.add_argument("--out",  default=None,
                        help="Output video path (default: dataset/preview.mp4)")
    parser.add_argument("--input-dir", default=None,
                        help="Folder with PNG frames (default: dataset/images_png)")
    args = parser.parse_args()

    input_dir = args.input_dir or os.path.join(PROJECT_ROOT, "dataset", "images_png")
    output    = args.out       or os.path.join(PROJECT_ROOT, "dataset", "preview.mp4")

    frames = sorted(glob.glob(os.path.join(input_dir, "frame_*.png")))
    if not frames:
        print(f"[make_video] No PNG frames found in {input_dir}")
        sys.exit(1)

    print(f"[make_video] {len(frames)} frames → {output}  @ {args.fps} fps")

    # Detect actual filename pattern from first frame
    sample = os.path.basename(frames[0])
    if sample.endswith("_0000.png"):
        pattern = os.path.join(input_dir, "frame_%05d_0000.png")
    elif sample.startswith("frame_") and sample.endswith(".png"):
        # strip "frame_" prefix and ".png" suffix, check remaining length
        middle = sample[len("frame_"):-len(".png")]
        pattern = os.path.join(input_dir, f"frame_%0{len(middle)}d.png")
    else:
        pattern = os.path.join(input_dir, "frame_%05d.png")

    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(args.fps),
        "-i", pattern,
        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",   # ensure even dimensions
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "18",
        output,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("[make_video] ffmpeg error:")
        print(result.stderr[-2000:])
        sys.exit(1)

    size_kb = os.path.getsize(output) // 1024
    print(f"[make_video] Done → {output}  ({size_kb} KB)")


if __name__ == "__main__":
    main()
