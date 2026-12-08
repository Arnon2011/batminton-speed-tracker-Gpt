"""Mobile-friendly badminton smash speed estimator.

The app deliberately extracts a reduced-size JPEG copy of each video frame to a
private temporary directory.  This keeps the upload itself and OpenCV's video
decoder out of session memory after preparation while preserving frame-by-frame
selection for a short, high-frame-rate clip.
"""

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
MAX_EXTRACTED_FRAMES = 1500
MAX_PREVIEW_WIDTH = 960
JPEG_QUALITY = 76
SUPPORTED_EXTENSIONS = {"mp4", "avi", "mov"}


def initialise_state() -> None:
    """Set only missing session values so interaction selections persist."""
    defaults: dict[str, Any] = {
        "prepared_video": None,
        "prepared_signature": None,
        "calibration": None,
        "start_point": None,
        "end_point": None,
        "last_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def clear_analysis_files() -> None:
    """Remove only the private frame folder made for this browser session."""
    prepared = st.session_state.get("prepared_video")
    if not prepared:
        return
    folder = Path(prepared.get("frame_dir", ""))
    temp_root = Path(tempfile.gettempdir()).resolve()
    try:
        # The prefix check protects against an accidental broad delete if state
        # is ever malformed or manually changed.
        if folder.exists() and temp_root in folder.resolve().parents and folder.name.startswith("smash_frames_"):
            shutil.rmtree(folder)
    except OSError:
        # The operating system will also clean its temporary directory later.
        pass


def reset_analysis() -> None:
    clear_analysis_files()
    st.session_state.prepared_video = None
    st.session_state.prepared_signature = None
    st.session_state.calibration = None
    st.session_state.start_point = None
    st.session_state.end_point = None
    st.session_state.last_result = None


def video_signature(uploaded_file: Any) -> str:
    """A lightweight identity that avoids re-extracting unchanged uploads."""
    upload_id = getattr(uploaded_file, "file_id", "")
    return f"{upload_id}|{uploaded_file.name}|{uploaded_file.size}"


def extract_video_frames(uploaded_file: Any, status: Any, progress: Any) -> dict[str, Any]:
    """Decode a short clip into downscaled JPEG frames, then delete the video."""
    extension = Path(uploaded_file.name).suffix.lower()
    source_path: Path | None = None
    frame_dir = Path(tempfile.mkdtemp(prefix="smash_frames_"))
    capture: cv2.VideoCapture | None = None

    try:
        status.write("**Uploading:** staging the video securely for decoding…")
        progress.progress(8, text="Uploading video")
        with tempfile.NamedTemporaryFile(suffix=extension, delete=False) as source_file:
            source_path = Path(source_file.name)
            uploaded_file.seek(0)
            shutil.copyfileobj(uploaded_file, source_file, length=1024 * 1024)

        status.write("**Extracting frames:** making lightweight, touch-ready previews…")
        progress.progress(15, text="Extracting frames")
        capture = cv2.VideoCapture(str(source_path))
        if not capture.isOpened():
            raise ValueError(
                "This video could not be decoded. Export a short H.264 MP4, AVI, or MOV clip and try again."
            )

        fps = float(capture.get(cv2.CAP_PROP_FPS))
        if not math.isfinite(fps) or fps < 1:
            raise ValueError("The video does not report a usable frame rate. Please export it again as MP4, AVI, or MOV.")

        reported_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        source_width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        source_height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if source_width < 2 or source_height < 2:
            raise ValueError("The video has invalid dimensions. Please choose a normal phone video export.")

        resize_factor = min(1.0, MAX_PREVIEW_WIDTH / source_width)
        preview_width = max(2, int(round(source_width * resize_factor)))
        preview_height = max(2, int(round(source_height * resize_factor)))

        frame_index = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            if frame_index >= MAX_EXTRACTED_FRAMES:
                raise ValueError(
                    "This clip contains more than 1,500 frames. Trim it to a 2–5 second moment around one smash, then upload again."
                )

            if resize_factor != 1.0:
                frame = cv2.resize(frame, (preview_width, preview_height), interpolation=cv2.INTER_AREA)
            encoded_ok, encoded = cv2.imencode(
                ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY]
            )
            if not encoded_ok:
                raise ValueError("A frame could not be prepared. Please try a standard H.264 MP4 export.")
            (frame_dir / f"frame_{frame_index:05d}.jpg").write_bytes(encoded.tobytes())
            frame_index += 1

            if frame_index % 8 == 0 or frame_index == reported_count:
                if reported_count > 0:
                    fraction = min(frame_index / reported_count, 1.0)
                    percent = 15 + int(fraction * 75)
                else:
                    percent = min(15 + frame_index // 4, 90)
                progress.progress(percent, text=f"Extracting frame {frame_index}")

        if frame_index < 2:
            raise ValueError("The video needs at least two readable frames. Please choose another short clip.")

        duration = frame_index / fps
        progress.progress(100, text="Frames ready")
        return {
            "frame_dir": str(frame_dir),
            "frame_count": frame_index,
            "fps": fps,
            "duration": duration,
            "source_width": source_width,
            "source_height": source_height,
            "preview_width": preview_width,
            "preview_height": preview_height,
        }
    except Exception:
        shutil.rmtree(frame_dir, ignore_errors=True)
        raise
    finally:
        if capture is not None:
            capture.release()
        # The original potentially-large movie is never kept between reruns.
        if source_path is not None:
            try:
                source_path.unlink(missing_ok=True)
            except OSError:
                pass


def load_frame(prepared: dict[str, Any], frame_index: int) -> Image.Image:
    frame_path = Path(prepared["frame_dir"]) / f"frame_{frame_index:05d}.jpg"
    with Image.open(frame_path) as image:
        return image.convert("RGB")


def canvas_dimensions(image: Image.Image, requested_width: int) -> tuple[int, int]:
    width = requested_width
    height = max(150, int(round(image.height * width / image.width)))
    return width, height


def points_from_canvas(json_data: dict[str, Any] | None) -> list[tuple[float, float]]:
    """Read last taps from drawable-canvas across its common Fabric formats."""
    if not json_data:
        return []
    points: list[tuple[float, float]] = []
    for item in json_data.get("objects", []):
        left = item.get("left")
        top = item.get("top")
        if isinstance(left, (int, float)) and isinstance(top, (int, float)):
            # Fabric point objects may be circles or tiny paths. Their left/top
            # are the usable touch location for the point tool.
            points.append((float(left), float(top)))
    return points


def distance(point_a: tuple[float, float], point_b: tuple[float, float]) -> float:
    return math.hypot(point_b[0] - point_a[0], point_b[1] - point_a[1])


def render_tap_canvas(
    image: Image.Image,
    key: str,
    canvas_width: int,
    help_text: str,
) -> list[tuple[float, float]]:
    """Show a tap-first canvas and return its currently drawn points."""
    width, height = canvas_dimensions(image, canvas_width)
    st.caption(help_text)
    result = st_canvas(
        fill_color="rgba(53, 208, 186, 0.35)",
        stroke_width=3,
        stroke_color="#35d0ba",
        background_color="#141b2d",
        background_image=image,
        update_streamlit=True,
        height=height,
        width=width,
        drawing_mode="point",
        point_display_radius=7,
        display_toolbar=True,
        key=key,
    )
    return points_from_canvas(result.json_data)


def render_instructions() -> None:
    with st.expander("How to Measure Your Smash (User Instructions)", expanded=True):
        st.markdown(
            """
1. **Record your video.** Put your phone on a tripod in a **side view**—perpendicular (90°) to the shuttlecock’s flight path—at about net height (**~1.55 m**). Use bright court lighting and record only **2–5 seconds** around one smash. Choose **60 fps**, or 120/240 fps slow motion if your phone supports it.
2. **Upload and pick a calibration mode.** Upload an MP4, AVI, or MOV (up to 200 MB). For the best result, use a known-length object in the **same plane of motion**: tap both ends and enter its meters. If no object is available, tightly frame a sharp shuttlecock, tap its **cork base** and **feather tip**, then choose the **0.066 m feather** preset. Tighter framing makes this small reference more reliable.
3. **Mark the start and end.** Scrub to the frame immediately after racket impact and tap the shuttlecock centre (**Point 1**). Move forward **2–5 frames** along its straight flight and tap the centre again (**Point 2**).
4. **Read your speed.** Select **Calculate Speed** to see the estimate in **km/h** and **m/s** right away.
            """
        )


def render_how_it_works() -> None:
    with st.expander("How it works", expanded=False):
        st.markdown(
            """
The app first converts pixels into real distance using your calibration: `scale = known meters ÷ pixel distance`. It then measures the shuttlecock movement between your two taps and divides by the frame-time gap: `Δt = Δframes ÷ FPS` and `speed = Δdistance ÷ Δt`.

This is an **estimate**. Keeping the reference object and shuttlecock in the same side-view plane is important; camera angle, motion blur, and choosing a frame after the shuttle starts slowing can affect the result.
            """
        )


def render_troubleshooting() -> None:
    st.subheader("Troubleshooting matrix")
    st.markdown(
        """
<table class="trouble-table">
  <thead><tr><th>What you see</th><th>Likely cause</th><th>Step-by-step fix</th></tr></thead>
  <tbody>
    <tr><td><strong>Speed exceeds 500 km/h</strong></td><td>Calibration line is too short, the unit is wrong, or start/end frames are wrong.</td><td>1. Re-check the reference length is in <strong>meters</strong>. 2. Re-tap a longer line in the same motion plane. 3. Choose frames right after impact, 2–5 frames apart.</td></tr>
    <tr><td><strong>Video won’t upload</strong></td><td>The file is over 200 MB, uses an unsupported codec/format, or the court signal is weak.</td><td>1. Trim to 2–5 seconds. 2. Export a standard H.264 MP4, AVI, or MOV. 3. Try stronger Wi-Fi/5G, then upload again.</td></tr>
    <tr><td><strong>Calibration points do not register</strong></td><td>The tap was outside the video canvas or the frame was still rendering.</td><td>1. Wait until the preview is fully visible. 2. Tap directly inside the image. 3. Use the point tool and tap twice; use the canvas trash icon to retry.</td></tr>
    <tr><td><strong>Shuttlecock is blurry or faint</strong></td><td>Shutter speed or frame rate is too low (often 24/30 fps).</td><td>1. Move to brighter lighting. 2. Record at 60 fps or 120/240 fps slow motion. 3. Keep the phone still and use a short side-view clip.</td></tr>
  </tbody>
</table>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Badminton Smash Speed Analyzer",
        page_icon="🏸",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    initialise_state()

    st.markdown(
        """
<style>
  .block-container { max-width: 920px; padding-top: 1.4rem; padding-bottom: 3rem; }
  html, body, [class*="css"] { font-size: 21px; }
  p, li, label, .stMarkdown, .stAlert, .stCaption { font-size: 21px !important; line-height: 1.5; }
  h1 { font-size: clamp(2rem, 8vw, 3.2rem) !important; line-height: 1.08 !important; }
  h2 { font-size: clamp(1.55rem, 6vw, 2.25rem) !important; }
  h3 { font-size: 1.35rem !important; }
  button, [data-baseweb="select"] *, input { font-size: 20px !important; }
  .hero-note { background: #132f38; border-left: 6px solid #35d0ba; border-radius: 10px; padding: 1rem 1.15rem; margin: 0.6rem 0 1.2rem; }
  .speed-result { background: linear-gradient(135deg, #123b43, #182543); border: 2px solid #35d0ba; border-radius: 16px; padding: 1.1rem; text-align: center; margin: 1rem 0; }
  .speed-result .number { color: #76f7dc; font-size: clamp(2rem, 10vw, 3.6rem); font-weight: 800; line-height: 1.08; }
  .speed-result .unit { font-size: 1.25rem; font-weight: 600; }
  .trouble-table { width: 100%; border-collapse: collapse; display: block; overflow-x: auto; font-size: 18px; }
  .trouble-table th, .trouble-table td { min-width: 170px; border: 1px solid #536078; padding: .8rem; vertical-align: top; text-align: left; }
  .trouble-table th { background: #22304d; color: #ffffff; }
  .trouble-table td { background: #151d2e; }
  [data-testid="stFileUploader"] section { padding: 1rem; }
</style>
        """,
        unsafe_allow_html=True,
    )

    st.title("🏸 Badminton Smash Speed Analyzer")
    st.markdown(
        '<div class="hero-note"><strong>Courtside-ready, phone-friendly estimate.</strong> Use a short, bright side-view clip for the clearest result. Your video is converted into temporary preview frames for this browser session and removed when you reset or prepare another clip.</div>',
        unsafe_allow_html=True,
    )
    render_instructions()
    st.info(
        "**System requirements:** MP4, AVI, or MOV • maximum 200 MB • short 2–5 second clip. "
        "Allow roughly **2–4 seconds of processing for each second of 60 fps video**, plus the time your phone needs to upload on court Wi-Fi/5G."
    )
    render_how_it_works()

    st.header("1. Upload and prepare your video")
    uploaded = st.file_uploader(
        "Choose a smash clip (MP4, AVI, or MOV; max 200 MB)",
        type=sorted(SUPPORTED_EXTENSIONS),
        key="video_upload",
        help="A 2–5 second, side-view clip keeps processing fast and accurate.",
    )

    if uploaded is not None:
        size_mb = uploaded.size / (1024 * 1024)
        st.caption(f"Selected: **{uploaded.name}** — {size_mb:.1f} MB")
        extension = Path(uploaded.name).suffix.lower().lstrip(".")
        if uploaded.size > MAX_UPLOAD_BYTES:
            st.error("This file is larger than 200 MB. Trim it to 2–5 seconds and export it again before uploading.")
        elif extension not in SUPPORTED_EXTENSIONS:
            st.error("Please choose an MP4, AVI, or MOV file.")
        else:
            signature = video_signature(uploaded)
            already_prepared = st.session_state.prepared_signature == signature and st.session_state.prepared_video
            if already_prepared:
                st.success("Video frames are ready. Continue to calibration below.")
            elif st.button("Prepare video frames", type="primary", use_container_width=True):
                reset_analysis()
                progress = st.progress(0, text="Starting")
                try:
                    with st.status("Preparing your video…", expanded=True) as status:
                        prepared = extract_video_frames(uploaded, status, progress)
                        status.update(label="Video ready for calibration", state="complete", expanded=False)
                    st.session_state.prepared_video = prepared
                    st.session_state.prepared_signature = signature
                    st.success(
                        f"Prepared {prepared['frame_count']} frames at {prepared['fps']:.1f} fps. The original video file has been removed from the processor."
                    )
                    st.rerun()
                except (ValueError, OSError) as error:
                    progress.empty()
                    st.error(str(error))

    # Do not accidentally let a newly selected clip be analysed with preview
    # frames from the previous one while the user is deciding whether to press
    # the prepare button.
    if uploaded is not None and st.session_state.prepared_signature != video_signature(uploaded):
        if st.session_state.prepared_video:
            st.info("A different clip is selected. Prepare it before continuing so no frames are mixed.")
        render_troubleshooting()
        return

    prepared = st.session_state.prepared_video
    if not prepared:
        render_troubleshooting()
        return

    frame_count = int(prepared["frame_count"])
    fps = float(prepared["fps"])
    st.success(
        f"Ready: {frame_count} frames • {prepared['duration']:.2f} seconds • {fps:.1f} fps • "
        f"preview {prepared['preview_width']}×{prepared['preview_height']} px"
    )
    st.caption("Tip: on a phone, use the 360 px canvas. A tablet or desktop can use a larger canvas for more precise taps.")
    canvas_width = st.select_slider(
        "Tap canvas size",
        options=[360, 480, 640, 800],
        value=360,
        help="Use 360 on most phones. All measurements stay internally consistent at any size.",
    )

    st.header("2. Calibrate pixel distance to real meters")
    calibration_mode = st.radio(
        "Calibration mode",
        ["Reference object (most accurate)", "Shuttlecock only (no extra object)"],
        horizontal=False,
    )
    preset_label = st.radio(
        "Known length",
        ["Custom meters", "1.00 m reference", "Racket length 0.675 m", "Shuttlecock feather 0.066 m"],
        horizontal=False,
        help="Use the shuttlecock feather option only for a sharp, tightly framed feather-to-cork measurement.",
    )
    preset_lengths = {
        "1.00 m reference": 1.00,
        "Racket length 0.675 m": 0.675,
        "Shuttlecock feather 0.066 m": 0.066,
    }
    if preset_label == "Custom meters":
        known_length = st.number_input(
            "Reference length in meters",
            min_value=0.001,
            max_value=10.0,
            value=1.0,
            step=0.001,
            format="%.3f",
        )
    else:
        known_length = preset_lengths[preset_label]
        st.caption(f"Selected reference length: **{known_length:.3f} m**")

    if calibration_mode.startswith("Shuttlecock") and preset_label != "Shuttlecock feather 0.066 m":
        st.warning("For shuttlecock-only calibration, select **Shuttlecock feather 0.066 m** and tap feather tip to cork base.")
    st.caption("Choose a frame where the reference is sharp. Tap its two endpoints; if you make a mistake, use the canvas trash icon and tap again.")
    calibration_frame = st.slider("Calibration frame", 0, frame_count - 1, min(frame_count - 1, max(0, int(fps))), key="calibration_frame")
    calibration_image = load_frame(prepared, calibration_frame)
    calibration_taps = render_tap_canvas(
        calibration_image,
        key=f"calibration_{st.session_state.prepared_signature}_{calibration_frame}_{canvas_width}",
        canvas_width=canvas_width,
        help_text="Tap two ends of the reference object. The two newest taps are used.",
    )
    selected_calibration_taps = calibration_taps[-2:]
    calibration_pixels = 0.0
    if len(selected_calibration_taps) == 2:
        calibration_pixels = distance(selected_calibration_taps[0], selected_calibration_taps[1])
        st.info(f"Live calibration span: **{calibration_pixels:.1f} pixels**")
        if calibration_pixels < 15:
            st.warning("That span is under 15 pixels. Zoom/frame tighter or use a longer reference for a more reliable scale.")
    else:
        st.warning("Waiting for two taps on the calibration frame.")

    if st.button("Save calibration", use_container_width=True, disabled=len(selected_calibration_taps) != 2):
        if calibration_pixels < 1:
            st.error("Those two taps overlap. Choose two distinct endpoints.")
        else:
            scale_progress = st.progress(0, text="Starting scale calibration")
            with st.status("Calibrating your pixel-to-meter scale…", expanded=True) as scale_status:
                scale_status.write("**Calibrating scale:** checking the two reference endpoints…")
                scale_progress.progress(50, text="Calibrating scale")
                scale = float(known_length) / calibration_pixels
                st.session_state.calibration = {
                    "mode": calibration_mode,
                    "preset": preset_label,
                    "length_m": float(known_length),
                    "pixel_span": calibration_pixels,
                    "scale_m_per_pixel": scale,
                    "frame": calibration_frame,
                }
                st.session_state.last_result = None
                scale_progress.progress(100, text="Scale calibrated")
                scale_status.update(label="Scale calibration complete", state="complete", expanded=False)
            st.success(f"Calibration saved: **{scale:.6f} meters per pixel**.")

    calibration = st.session_state.calibration
    if not calibration:
        render_troubleshooting()
        return

    st.success(
        f"Scale saved from {calibration['preset'].lower()}: {calibration['length_m']:.3f} m over "
        f"{calibration['pixel_span']:.1f} pixels."
    )
    st.header("3. Mark shuttlecock Point 1 and Point 2")
    st.caption("Choose the centre of the shuttlecock just after impact, then the centre 2–5 frames later on the straight flight path.")

    point_one = st.session_state.start_point
    default_start_frame = min(frame_count - 2, calibration_frame + 1)
    start_frame = st.slider(
        "Point 1 frame — immediately after impact",
        0,
        frame_count - 2,
        int(point_one["frame"] if point_one else default_start_frame),
        key="start_frame",
    )
    start_image = load_frame(prepared, start_frame)
    start_taps = render_tap_canvas(
        start_image,
        key=f"start_{st.session_state.prepared_signature}_{start_frame}_{canvas_width}",
        canvas_width=canvas_width,
        help_text="Tap the centre of the shuttlecock once for Point 1. The newest tap is used.",
    )
    if start_taps:
        st.info(f"Point 1 candidate: ({start_taps[-1][0]:.0f}, {start_taps[-1][1]:.0f}) pixels")
    if st.button("Save Point 1", use_container_width=True, disabled=not start_taps):
        tracking_progress = st.progress(0, text="Saving Point 1")
        with st.status("Tracking shuttlecock…", expanded=True) as tracking_status:
            tracking_status.write("**Tracking shuttlecock:** saving the selected centre point and frame…")
            tracking_progress.progress(100, text="Point 1 saved")
            st.session_state.start_point = {"frame": start_frame, "point": start_taps[-1]}
            st.session_state.end_point = None
            st.session_state.last_result = None
            tracking_status.update(label="Point 1 ready", state="complete", expanded=False)
        st.success("Point 1 saved. Now mark Point 2 a few frames later.")

    point_one = st.session_state.start_point
    if not point_one:
        render_troubleshooting()
        return

    min_end_frame = min(frame_count - 1, int(point_one["frame"]) + 1)
    recommended_end = min(frame_count - 1, int(point_one["frame"]) + 3)
    saved_end = st.session_state.end_point
    default_end = int(saved_end["frame"]) if saved_end and saved_end["frame"] >= min_end_frame else recommended_end
    end_frame = st.slider(
        "Point 2 frame — 2–5 frames after Point 1 is best",
        min_end_frame,
        frame_count - 1,
        default_end,
        key="end_frame",
    )
    frame_gap = end_frame - int(point_one["frame"])
    if not 2 <= frame_gap <= 5:
        st.warning(f"These frames are {frame_gap} apart. 2–5 frames is recommended for a reliable immediate-post-impact estimate.")
    end_image = load_frame(prepared, end_frame)
    end_taps = render_tap_canvas(
        end_image,
        key=f"end_{st.session_state.prepared_signature}_{end_frame}_{canvas_width}",
        canvas_width=canvas_width,
        help_text="Tap the centre of the shuttlecock once for Point 2. The newest tap is used.",
    )
    if end_taps:
        st.info(f"Point 2 candidate: ({end_taps[-1][0]:.0f}, {end_taps[-1][1]:.0f}) pixels")
    if st.button("Save Point 2", use_container_width=True, disabled=not end_taps):
        tracking_progress = st.progress(0, text="Saving Point 2")
        with st.status("Tracking shuttlecock…", expanded=True) as tracking_status:
            tracking_status.write("**Tracking shuttlecock:** saving the selected centre point and frame…")
            tracking_progress.progress(100, text="Point 2 saved")
            st.session_state.end_point = {"frame": end_frame, "point": end_taps[-1]}
            st.session_state.last_result = None
            tracking_status.update(label="Point 2 ready", state="complete", expanded=False)
        st.success("Point 2 saved. You can now calculate the speed.")

    point_two = st.session_state.end_point
    if point_two:
        saved_gap = int(point_two["frame"]) - int(point_one["frame"])
        st.success(f"Tracking saved: Point 1 frame {point_one['frame']} → Point 2 frame {point_two['frame']} ({saved_gap} frames).")
        if st.button("Calculate Speed", type="primary", use_container_width=True):
            calc_progress = st.progress(0, text="Starting calculation")
            with st.status("Computing your smash speed…", expanded=True) as calc_status:
                calc_status.write("**Calibrating scale:** checking your pixel-to-meter reference…")
                calc_progress.progress(25, text="Calibrating scale")
                scale = float(calibration["scale_m_per_pixel"])
                calc_status.write("**Tracking shuttlecock:** measuring the two selected centre points…")
                calc_progress.progress(55, text="Tracking shuttlecock")
                pixel_distance = distance(point_one["point"], point_two["point"])
                meters = pixel_distance * scale
                frame_delta = int(point_two["frame"]) - int(point_one["frame"])
                seconds = frame_delta / fps
                calc_status.write("**Computing velocity:** dividing calibrated distance by frame time…")
                calc_progress.progress(85, text="Computing velocity")
                mps = meters / seconds
                kmh = mps * 3.6
                st.session_state.last_result = {
                    "mps": mps,
                    "kmh": kmh,
                    "pixel_distance": pixel_distance,
                    "distance_m": meters,
                    "frame_delta": frame_delta,
                    "seconds": seconds,
                }
                calc_progress.progress(100, text="Speed ready")
                calc_status.update(label="Speed calculation complete", state="complete", expanded=False)

    result = st.session_state.last_result
    if result:
        st.markdown(
            f'''<div class="speed-result"><div>Estimated smash speed</div><div class="number">{result["kmh"]:.1f} km/h</div><div class="unit">({result["mps"]:.1f} m/s)</div></div>''',
            unsafe_allow_html=True,
        )
        st.caption(
            f"Calculation: {result['pixel_distance']:.1f} pixels × scale = {result['distance_m']:.3f} m over "
            f"{result['frame_delta']} frames ({result['seconds']:.4f} s at {fps:.1f} fps)."
        )
        if result["kmh"] > 500:
            st.warning(
                "This estimate exceeds 500 km/h. Re-check the reference is in meters, use a longer calibration span in the same plane, and confirm the two frames follow the shuttlecock immediately after impact."
            )
        if result["pixel_distance"] < 5:
            st.warning("The shuttlecock moved under 5 pixels between your taps. Choose clearer frames or a slightly larger frame gap.")

    st.divider()
    if st.button("Start over and delete temporary frames", use_container_width=True):
        reset_analysis()
        st.success("Temporary frames have been removed. You can choose another short video above.")
        st.rerun()
    render_troubleshooting()
    st.caption("For training feedback only—not a certified speed measurement. Keep your phone and tripod safely clear of play.")


if __name__ == "__main__":
    main()
