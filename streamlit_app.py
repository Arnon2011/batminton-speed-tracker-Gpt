"""Landscape-first, mobile-friendly badminton smash speed estimator."""

from __future__ import annotations

import math
import shutil
import tempfile
from pathlib import Path
from typing import Any

import cv2
import streamlit as st
from PIL import Image
from streamlit_drawable_canvas import st_canvas


MAX_UPLOAD_BYTES = 200 * 1024 * 1024
MAX_FRAMES = 1500
MAX_PREVIEW_WIDTH = 960
JPEG_QUALITY = 76


def initialize_state() -> None:
    for name, value in {
        "prepared": None,
        "prepared_signature": None,
        "calibration": None,
        "point_one": None,
        "point_two": None,
        "result": None,
    }.items():
        if name not in st.session_state:
            st.session_state[name] = value


def remove_session_frames() -> None:
    """Delete only the app-created temporary frame directory for this session."""
    prepared = st.session_state.get("prepared")
    if not prepared:
        return
    folder = Path(prepared.get("frame_dir", ""))
    temp_root = Path(tempfile.gettempdir()).resolve()
    try:
        if folder.exists() and temp_root in folder.resolve().parents and folder.name.startswith("smash_frames_"):
            shutil.rmtree(folder)
    except OSError:
        pass


def reset_session() -> None:
    remove_session_frames()
    for name in ("prepared", "prepared_signature", "calibration", "point_one", "point_two", "result"):
        st.session_state[name] = None


def upload_signature(upload: Any) -> str:
    return f"{getattr(upload, 'file_id', '')}|{upload.name}|{upload.size}"


def prepare_video(upload: Any, progress: Any, status: Any) -> dict[str, Any]:
    """Write one temporary movie, extract smaller JPEG frames, then remove it."""
    source_path: Path | None = None
    capture: cv2.VideoCapture | None = None
    frame_dir = Path(tempfile.mkdtemp(prefix="smash_frames_"))
    suffix = Path(upload.name).suffix.lower()
    try:
        status.write("**Uploading:** staging the clip for secure decoding…")
        progress.progress(8, text="Uploading video")
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary_movie:
            source_path = Path(temporary_movie.name)
            upload.seek(0)
            shutil.copyfileobj(upload, temporary_movie, length=1024 * 1024)

        status.write("**Extracting frames:** creating lightweight touch-ready previews…")
        progress.progress(15, text="Extracting frames")
        capture = cv2.VideoCapture(str(source_path))
        if not capture.isOpened():
            raise ValueError("This video cannot be decoded. Export a short H.264 MP4, AVI, or MOV clip and try again.")

        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or fps < 1:
            raise ValueError("The video has no usable frame-rate information. Please export it again.")
        expected_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        source_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        source_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if source_width < 2 or source_height < 2:
            raise ValueError("The video dimensions are not usable. Please choose a normal phone video export.")

        ratio = min(1.0, MAX_PREVIEW_WIDTH / source_width)
        preview_width = max(2, round(source_width * ratio))
        preview_height = max(2, round(source_height * ratio))
        frame_number = 0

        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_number >= MAX_FRAMES:
                raise ValueError("This clip has over 1,500 frames. Trim it to 2–5 seconds around one smash and try again.")
            if ratio != 1.0:
                frame = cv2.resize(frame, (preview_width, preview_height), interpolation=cv2.INTER_AREA)
            encoded_ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            if not encoded_ok:
                raise ValueError("A preview frame could not be made. Try a standard H.264 MP4 export.")
            (frame_dir / f"frame_{frame_number:05d}.jpg").write_bytes(encoded.tobytes())
            frame_number += 1
            if frame_number % 8 == 0:
                if expected_frames > 0:
                    percentage = min(90, 15 + int(75 * frame_number / expected_frames))
                else:
                    percentage = min(90, 15 + frame_number // 4)
                progress.progress(percentage, text=f"Extracting frame {frame_number}")

        if frame_number < 2:
            raise ValueError("The clip needs at least two readable frames. Choose another short video.")
        progress.progress(100, text="Frames ready")
        return {
            "frame_dir": str(frame_dir),
            "frame_count": frame_number,
            "fps": fps,
            "duration": frame_number / fps,
            "preview_width": preview_width,
            "preview_height": preview_height,
        }
    except Exception:
        shutil.rmtree(frame_dir, ignore_errors=True)
        raise
    finally:
        if capture is not None:
            capture.release()
        if source_path is not None:
            try:
                source_path.unlink(missing_ok=True)
            except OSError:
                pass


def read_frame(prepared: dict[str, Any], index: int) -> Image.Image:
    path = Path(prepared["frame_dir"]) / f"frame_{index:05d}.jpg"
    with Image.open(path) as image:
        return image.convert("RGB")


def selected_points(canvas_data: dict[str, Any] | None) -> list[tuple[float, float]]:
    if not canvas_data:
        return []
    taps: list[tuple[float, float]] = []
    for item in canvas_data.get("objects", []):
        if isinstance(item.get("left"), (int, float)) and isinstance(item.get("top"), (int, float)):
            taps.append((float(item["left"]), float(item["top"])))
    return taps


def measure(point_a: tuple[float, float], point_b: tuple[float, float]) -> float:
    return math.hypot(point_b[0] - point_a[0], point_b[1] - point_a[1])


def tap_canvas(image: Image.Image, key: str, width: int, prompt: str) -> list[tuple[float, float]]:
    height = max(170, round(image.height * width / image.width))
    st.caption(prompt)
    response = st_canvas(
        fill_color="rgba(100, 255, 220, 0.32)",
        stroke_color="#47e5c5",
        stroke_width=3,
        background_color="#101827",
        background_image=image,
        drawing_mode="point",
        point_display_radius=9,
        display_toolbar=True,
        update_streamlit=True,
        height=height,
        width=width,
        key=key,
    )
    return selected_points(response.json_data)


def show_help() -> None:
    with st.expander("How to Measure Your Smash (User Instructions)", expanded=True):
        st.markdown(
            """
1. **Record your video.** Put your phone on a tripod in a **side view**, perpendicular (90°) to the shuttlecock’s flight path, at about net height (**~1.55 m**). Use bright lighting and record just **2–5 seconds** around one smash at **60 fps** or 120/240 fps slow motion.
2. **Upload and calibrate.** Upload an MP4, AVI, or MOV (maximum 200 MB). Best option: put a known-length object in the **same plane** as the shuttlecock and tap both ends. If you have no object, tightly frame a sharp shuttlecock, tap its cork base and feather tip, then use the **0.066 m shuttlecock-feather** preset.
3. **Mark the flight.** Choose the frame right after impact and tap the shuttlecock centre (**Point 1**). Move **2–5 frames** forward along the straight flight and tap its centre again (**Point 2**).
4. **Calculate.** Select **Calculate Speed** to read the estimate in both **km/h** and **m/s**.
            """
        )


def troubleshooting() -> None:
    st.subheader("Troubleshooting matrix")
    st.markdown(
        """
| What you see | Cause | Step-by-step fix |
|---|---|---|
| **Speed exceeds 500 km/h** | Calibration line is too short, the unit is wrong, or the frames are wrong. | Re-check that the reference is in **meters**; tap a longer reference in the same motion plane; choose two frames right after impact. |
| **Video won’t upload** | File is over 200 MB, codec is unsupported, or court signal is weak. | Trim to 2–5 seconds; export H.264 MP4, AVI, or MOV; then retry on stronger Wi-Fi/5G. |
| **Calibration taps do not register** | Tap was outside the canvas or before the preview finished loading. | Wait for the frame, tap inside the image bounds, and use the canvas trash icon before trying again. |
| **Shuttlecock is blurry/faint** | Shutter speed or frame rate is too low. | Record in brighter light at 60 fps or 120/240 fps slow motion, with a stable side view. |
        """
    )


def main() -> None:
    st.set_page_config(page_title="Badminton Smash Speed Analyzer", page_icon="🏸", layout="wide", initial_sidebar_state="collapsed")
    initialize_state()
    st.markdown(
        """
<style>
  .block-container { max-width: 1440px; padding-top: 1rem; padding-bottom: 2rem; }
  html, body, [class*="css"] { font-size: 21px; }
  p, li, label, .stMarkdown, .stAlert, .stCaption { font-size: 21px !important; line-height: 1.45; }
  h1 { font-size: clamp(2.1rem, 5vw, 3.7rem) !important; line-height: 1.05 !important; }
  h2 { font-size: clamp(1.65rem, 3vw, 2.45rem) !important; }
  button, input, [data-baseweb="select"] * { font-size: 20px !important; }
  .landscape-banner { background: linear-gradient(100deg, #143d4b, #182847); border-left: 7px solid #54e5c7; border-radius: 13px; padding: 1rem 1.25rem; margin: .5rem 0 1rem; }
  .speed-card { background: linear-gradient(135deg, #123d44, #1b2549); border: 2px solid #54e5c7; border-radius: 18px; padding: 1rem 1.4rem; text-align: center; margin: 1rem 0; }
  .speed-value { color: #85fae1; font-size: clamp(2.2rem, 6vw, 4.2rem); font-weight: 850; line-height: 1.1; }
  [data-testid="stHorizontalBlock"] { align-items: flex-start; }
  @media (orientation: landscape) and (max-height: 620px) {
    .block-container { padding-top: .55rem; max-width: 1500px; }
    .stExpander { margin-bottom: .35rem; }
  }
  @media (max-width: 820px) {
    [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width: 100% !important; }
  }
</style>
        """,
        unsafe_allow_html=True,
    )

    st.title("🏸 Badminton Smash Speed Analyzer")
    st.markdown(
        '<div class="landscape-banner"><strong>Landscape courtside workspace.</strong> Turn your phone sideways for the most comfortable frame selection and the largest tap canvas. Portrait screens automatically stack the controls.</div>',
        unsafe_allow_html=True,
    )
    show_help()
    st.info("**Supported:** MP4, AVI, MOV • **Maximum:** 200 MB • **Estimate:** about 2–4 processing seconds per second of 60 fps video, plus mobile upload time on Wi-Fi/5G.")
    with st.expander("How it works"):
        st.markdown("The app calculates `scale = known meters ÷ pixel distance`, then uses `Δt = Δframes ÷ FPS` and `speed = calibrated distance ÷ Δt`. This is a training estimate: keep the reference and shuttlecock in the same side-view plane for the best result.")

    st.header("1. Upload and prepare")
    upload_column, info_column = st.columns([3, 2], gap="large")
    with upload_column:
        uploaded = st.file_uploader("Choose a smash clip (MP4, AVI, or MOV; max 200 MB)", type=["mp4", "avi", "mov"], key="video_upload")
    with info_column:
        st.markdown("**Best recording setup**")
        st.markdown("Side view • tripod • net height • bright light • one short smash • 60 fps or slow motion")

    if uploaded is not None:
        size_mb = uploaded.size / (1024 * 1024)
        st.caption(f"Selected: **{uploaded.name}** — {size_mb:.1f} MB")
        signature = upload_signature(uploaded)
        if uploaded.size > MAX_UPLOAD_BYTES:
            st.error("This file is over 200 MB. Trim the clip to 2–5 seconds, then upload it again.")
        elif st.session_state.prepared_signature == signature and st.session_state.prepared:
            st.success("Frames are ready. Continue to the landscape calibration workspace below.")
        elif st.button("Prepare video frames", type="primary", use_container_width=True):
            reset_session()
            progress = st.progress(0, text="Starting")
            try:
                with st.status("Preparing your video…", expanded=True) as status:
                    prepared = prepare_video(uploaded, progress, status)
                    status.update(label="Video ready for calibration", state="complete", expanded=False)
                st.session_state.prepared = prepared
                st.session_state.prepared_signature = signature
                st.rerun()
            except (ValueError, OSError) as error:
                progress.empty()
                st.error(str(error))

    if uploaded is not None and st.session_state.prepared_signature != upload_signature(uploaded):
        if st.session_state.prepared:
            st.info("A new clip is selected. Prepare it before continuing, so frames from different clips never mix.")
        troubleshooting()
        return

    prepared = st.session_state.prepared
    if not prepared:
        troubleshooting()
        return

    frame_count = int(prepared["frame_count"])
    fps = float(prepared["fps"])
    st.success(f"Ready: {frame_count} frames • {prepared['duration']:.2f} seconds • {fps:.1f} fps • preview {prepared['preview_width']}×{prepared['preview_height']} px")
    canvas_width = st.select_slider(
        "Landscape tap-canvas width",
        options=[420, 560, 720, 900],
        value=560,
        help="560 px suits most landscape phones; choose 720 or 900 on a tablet or laptop.",
    )

    st.header("2. Calibrate pixels to real meters")
    calibration_controls, calibration_canvas = st.columns([1, 2], gap="large")
    with calibration_controls:
        mode = st.radio("Calibration mode", ["Reference object (most accurate)", "Shuttlecock only (no extra object)"])
        preset = st.radio("Known length", ["Custom meters", "1.00 m reference", "Racket length 0.675 m", "Shuttlecock feather 0.066 m"])
        preset_values = {"1.00 m reference": 1.0, "Racket length 0.675 m": 0.675, "Shuttlecock feather 0.066 m": 0.066}
        if preset == "Custom meters":
            length_m = st.number_input("Reference length in meters", min_value=0.001, max_value=10.0, value=1.0, step=0.001, format="%.3f")
        else:
            length_m = preset_values[preset]
            st.caption(f"Reference: **{length_m:.3f} m**")
        if mode.startswith("Shuttlecock") and preset != "Shuttlecock feather 0.066 m":
            st.warning("For shuttlecock-only calibration, select the 0.066 m feather preset and tap cork base to feather tip.")
        calibration_frame = st.slider("Calibration frame", 0, frame_count - 1, min(frame_count - 1, max(0, int(fps))))
        st.markdown("Tap the two reference endpoints in the canvas alongside this panel. Use the trash icon to retry.")
    with calibration_canvas:
        calibration_image = read_frame(prepared, calibration_frame)
        calibration_taps = tap_canvas(calibration_image, f"calibration_{st.session_state.prepared_signature}_{calibration_frame}_{canvas_width}", canvas_width, "Tap both ends of the reference. The newest two taps are used.")[-2:]

    calibration_pixels = measure(calibration_taps[0], calibration_taps[1]) if len(calibration_taps) == 2 else 0.0
    if calibration_pixels:
        st.info(f"Live calibration span: **{calibration_pixels:.1f} pixels**")
        if calibration_pixels < 15:
            st.warning("This line is under 15 pixels. Tighten the framing or use a longer reference for a more reliable scale.")
    else:
        st.warning("Waiting for two calibration taps.")
    if st.button("Save calibration", use_container_width=True, disabled=not calibration_pixels):
        calibration_progress = st.progress(0, text="Starting scale calibration")
        with st.status("Calibrating your pixel-to-meter scale…", expanded=True) as status:
            status.write("**Calibrating scale:** checking the selected reference endpoints…")
            calibration_progress.progress(55, text="Calibrating scale")
            st.session_state.calibration = {
                "scale": float(length_m) / calibration_pixels,
                "length": float(length_m),
                "pixels": calibration_pixels,
                "preset": preset,
            }
            st.session_state.result = None
            calibration_progress.progress(100, text="Scale calibrated")
            status.update(label="Scale calibration complete", state="complete", expanded=False)
        st.success(f"Saved: **{st.session_state.calibration['scale']:.6f} meters per pixel**.")

    calibration = st.session_state.calibration
    if not calibration:
        troubleshooting()
        return

    st.header("3. Track the shuttlecock in landscape")
    st.caption("Mark the shuttlecock centre immediately after impact, then again 2–5 frames later. The paired panels keep the two frames visible side by side on wider screens.")
    point_one_panel, point_two_panel = st.columns(2, gap="large")
    with point_one_panel:
        start_saved = st.session_state.point_one
        default_start = int(start_saved["frame"]) if start_saved else min(frame_count - 2, int(fps))
        start_frame = st.slider("Point 1 frame — just after impact", 0, frame_count - 2, default_start, key="start_frame")
        start_taps = tap_canvas(read_frame(prepared, start_frame), f"point_one_{st.session_state.prepared_signature}_{start_frame}_{canvas_width}", canvas_width, "Tap the shuttlecock centre once. The newest tap is used.")
        if start_taps:
            st.info(f"Point 1 candidate: ({start_taps[-1][0]:.0f}, {start_taps[-1][1]:.0f}) px")
        if st.button("Save Point 1", use_container_width=True, disabled=not start_taps):
            point_progress = st.progress(0, text="Saving Point 1")
            with st.status("Tracking shuttlecock…", expanded=True) as status:
                status.write("**Tracking shuttlecock:** saving Point 1 and its video frame…")
                st.session_state.point_one = {"frame": start_frame, "point": start_taps[-1]}
                st.session_state.point_two = None
                st.session_state.result = None
                point_progress.progress(100, text="Point 1 saved")
                status.update(label="Point 1 ready", state="complete", expanded=False)
            st.success("Point 1 saved. Mark Point 2 in the next panel.")

    point_one = st.session_state.point_one
    with point_two_panel:
        if point_one:
            minimum_end = min(frame_count - 1, int(point_one["frame"]) + 1)
            recommended_end = min(frame_count - 1, int(point_one["frame"]) + 3)
            end_saved = st.session_state.point_two
            default_end = int(end_saved["frame"]) if end_saved and end_saved["frame"] >= minimum_end else recommended_end
            end_frame = st.slider("Point 2 frame — ideally 2–5 frames later", minimum_end, frame_count - 1, default_end, key="end_frame")
            gap = end_frame - int(point_one["frame"])
            if not 2 <= gap <= 5:
                st.warning(f"The chosen frames are {gap} apart. A gap of 2–5 frames is recommended.")
            end_taps = tap_canvas(read_frame(prepared, end_frame), f"point_two_{st.session_state.prepared_signature}_{end_frame}_{canvas_width}", canvas_width, "Tap the shuttlecock centre once. The newest tap is used.")
            if end_taps:
                st.info(f"Point 2 candidate: ({end_taps[-1][0]:.0f}, {end_taps[-1][1]:.0f}) px")
            if st.button("Save Point 2", use_container_width=True, disabled=not end_taps):
                point_progress = st.progress(0, text="Saving Point 2")
                with st.status("Tracking shuttlecock…", expanded=True) as status:
                    status.write("**Tracking shuttlecock:** saving Point 2 and its video frame…")
                    st.session_state.point_two = {"frame": end_frame, "point": end_taps[-1]}
                    st.session_state.result = None
                    point_progress.progress(100, text="Point 2 saved")
                    status.update(label="Point 2 ready", state="complete", expanded=False)
                st.success("Point 2 saved. You can calculate the speed below.")
        else:
            st.info("Save Point 1 first. Point 2 will then appear here so both views stay easy to compare.")

    point_one = st.session_state.point_one
    point_two = st.session_state.point_two
    if point_one and point_two:
        selected_gap = int(point_two["frame"]) - int(point_one["frame"])
        st.success(f"Tracking saved: frame {point_one['frame']} → frame {point_two['frame']} ({selected_gap} frames).")
        if st.button("Calculate Speed", type="primary", use_container_width=True):
            velocity_progress = st.progress(0, text="Starting calculation")
            with st.status("Computing your smash speed…", expanded=True) as status:
                status.write("**Calibrating scale:** applying your pixels-to-meters reference…")
                velocity_progress.progress(25, text="Calibrating scale")
                status.write("**Tracking shuttlecock:** measuring Point 1 to Point 2…")
                pixel_distance = measure(point_one["point"], point_two["point"])
                velocity_progress.progress(60, text="Tracking shuttlecock")
                frame_delta = int(point_two["frame"]) - int(point_one["frame"])
                seconds = frame_delta / fps
                meters = pixel_distance * float(calibration["scale"])
                mps = meters / seconds
                kmh = mps * 3.6
                status.write("**Computing velocity:** calibrated distance divided by frame time…")
                velocity_progress.progress(90, text="Computing velocity")
                st.session_state.result = {"kmh": kmh, "mps": mps, "pixels": pixel_distance, "meters": meters, "frames": frame_delta, "seconds": seconds}
                velocity_progress.progress(100, text="Speed ready")
                status.update(label="Speed calculation complete", state="complete", expanded=False)

    result = st.session_state.result
    if result:
        st.markdown(f'<div class="speed-card"><div>Estimated smash speed</div><div class="speed-value">{result["kmh"]:.1f} km/h</div><div><strong>({result["mps"]:.1f} m/s)</strong></div></div>', unsafe_allow_html=True)
        st.caption(f"{result['pixels']:.1f} pixels × calibration = {result['meters']:.3f} m over {result['frames']} frames ({result['seconds']:.4f} seconds at {fps:.1f} fps).")
        if result["kmh"] > 500:
            st.warning("This is above 500 km/h. Re-check the meter value, use a longer calibration line in the shuttlecock’s plane, and verify the two frames immediately follow impact.")
        if result["pixels"] < 5:
            st.warning("The shuttlecock moved under 5 pixels. Choose clearer frames or a slightly larger frame gap.")

    st.divider()
    if st.button("Start over and delete temporary frames", use_container_width=True):
        reset_session()
        st.rerun()
    troubleshooting()
    st.caption("Training feedback only—not a certified speed measurement. Keep the tripod and phone safely outside the playing area.")


if __name__ == "__main__":
    main()
