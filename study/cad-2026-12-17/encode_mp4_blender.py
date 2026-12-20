"""Blender 5.2 LTS headless Video Sequence Editor encoder for Bagong Daungan showcase MP4."""

import argparse
import pathlib
import sys

import bpy

assert bpy.app.version[:2] == (5, 2), f"Expected Blender 5.2.x, got {bpy.app.version}"


def parse_args():
    argv = sys.argv
    user_args = argv[argv.index("--") + 1 :] if "--" in argv else []
    ap = argparse.ArgumentParser(description="Encode PNG frame sequence into H.264 MP4 via Blender VSE.")
    ap.add_argument("--frames-dir", required=True)
    ap.add_argument("--out-mp4", required=True)
    ap.add_argument("--fps", type=int, default=30)
    return ap.parse_args(user_args)


def main() -> int:
    args = parse_args()
    frames_dir = pathlib.Path(args.frames_dir).resolve()
    out_mp4 = pathlib.Path(args.out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    frames = sorted(frames_dir.glob("frame_*.png"))
    assert frames, f"No frame_*.png files found in {frames_dir}"

    scene = bpy.context.scene
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = args.fps
    scene.render.fps_base = 1.0
    scene.frame_start = 1
    scene.frame_end = len(frames)

    # Preserve VTK sRGB lighting without AgX tone-curve shift
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    # In Blender 5.x, media_type must be set to 'VIDEO' before setting ffmpeg fields
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(out_mp4)

    se = scene.sequence_editor_create()
    strip = se.strips.new_image(
        name="BagongStudioFrames",
        filepath=str(frames[0]),
        channel=1,
        frame_start=1,
    )
    for p in frames[1:]:
        strip.elements.append(p.name)
    strip.frame_final_duration = len(frames)

    bpy.ops.render.render(animation=True)
    assert out_mp4.exists(), f"MP4 not created at {out_mp4}"
    size_bytes = out_mp4.stat().st_size
    assert size_bytes > 1_000_000, f"Suspiciously small MP4 ({size_bytes} bytes)"
    print(f"PASS: Encoded {len(frames)} frames ({len(frames) / args.fps:.1f}s @ {args.fps}fps) -> {out_mp4} ({size_bytes / (1024 * 1024):.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
