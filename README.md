# Badminton Smash Speed Analyzer

A mobile-first Streamlit app that estimates a badminton smash’s immediate post-impact speed from a short side-view video. A player calibrates pixels to meters with either a known object or a shuttlecock feather, then taps the shuttlecock on two frames. The app reports the result in both **km/h** and **m/s**.

This is a training estimate, not a certified measurement. For a useful result, keep the calibration reference and shuttlecock in the same side-view plane.

## Repository structure

```text
badminton-smash-speed-analyzer/
├── .streamlit/
│   └── config.toml
├── streamlit_app.py
├── requirements.txt
├── packages.txt
└── README.md
```

## Included features

- Touch-friendly, single-column layout for phone browsers, with dark high-contrast styling and a minimum 21 px base text size.
- A prominent first-use guide: recording setup, reference-object versus shuttlecock-only calibration, frame marking, and results.
- MP4, AVI, and MOV support up to 200 MB. The Streamlit configuration explicitly enables the 200 MB upload limit.
- `opencv-python-headless` only—suitable for server hosting without a desktop display.
- Temporary-file workflow: the uploaded movie is written to a `NamedTemporaryFile`, decoded into smaller JPEG preview frames, then deleted immediately. Preview frames live only in the server’s temporary folder for the current session and are deleted when the user starts over or prepares another clip.
- Canvas point selection with live calibration-pixel feedback, common reference presets, and a gentle warning for calibration lines shorter than 15 pixels.
- Visible progress/status messages for upload staging, frame extraction, scale calibration, shuttlecock tracking, and velocity calculation.
- Built-in physics explanation, troubleshooting matrix, and a result warning for estimates above 500 km/h.

## Run locally (optional)

This is only useful for previewing the app before publishing; players do **not** need Python once the public link is deployed.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Open the URL Streamlit displays, usually `http://localhost:8501`.

## Publish free on GitHub + Streamlit Community Cloud

1. Create a new GitHub repository named `badminton-smash-speed-analyzer`. Keep it public if using the free Streamlit Community Cloud offering.
2. Upload every file in this folder, preserving the `.streamlit/config.toml` folder and file. Commit and push the repository’s default branch (usually `main`).
3. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
4. Select **Create app**, choose the repository, choose branch `main`, and set the main file path to `streamlit_app.py`.
5. Select **Deploy**. Streamlit installs `requirements.txt` and the Linux packages in `packages.txt`, then shows a public HTTPS URL such as `https://your-app-name.streamlit.app`.
6. Test that URL on a phone with a small MP4 before sharing it with players. If a deployment log reports a missing system codec, redeploy after confirming `packages.txt` remains in the repository root.
7. Copy the HTTPS URL from the Streamlit share menu. It is the courtside link for testers; they need only a mobile browser and an internet connection.

### Make a QR code for courtside testing

On a desktop in Chrome, open the public Streamlit URL, use the address-bar **Share** control, choose **Create QR code**, and download the image. Print it or show it on a tablet at the court. Test the QR code using a phone camera before the session. Keep the written HTTPS link beside the QR code in case someone’s camera cannot scan it.

## Player guidance to display with the QR code

1. Record a 2–5 second side-view video at net height, using 60 fps or slow motion in bright lighting.
2. Open the QR-code link on a phone and follow the app’s built-in steps without help.
3. Use a known reference in the shuttlecock’s plane whenever possible. The shuttlecock-feather preset is a fallback and needs a tightly framed, sharp image.
4. Do not upload someone else’s video without their permission. Keep phones, tripods, and testers outside the playing area.

---

# User Testing & Evaluation Protocol

Use this sheet with **at least three independent badminton players** and their own mobile devices. The goal is to test first-attempt usability—not to coach the tester through the interface.

## Test goal

Check whether a player can independently open the live app, understand the on-screen instructions, calibrate a short smash clip, and get a plausible speed result on their first attempt without verbal help from a developer or observer.

## Participants and preparation

- Recruit at least 3 players. Give each a participant ID such as P01, P02, and P03; do not collect more personal information than is necessary.
- Each player uses their own phone and usual browser where possible.
- Put a stable phone/tripod at a safe side-view position, roughly net height. Have a 1.0 m object or a racket available; shuttlecock-only calibration is permitted when no reference object is used.
- Give every tester the same public URL or QR code. Explain that they may stop at any time and that video sharing is optional. Do not record or publish their video without permission.
- The observer may watch and timestamp tasks, but must give **zero verbal instructions, hints, or corrections** until the first attempt ends.

## Unassisted first-attempt task script

Read this once, exactly as written:

> “Please open this link on your phone. Using only the instructions in the app, record or choose a short smash video, select a calibration method, mark the two shuttlecock points, and get a speed result. Work as you normally would. I cannot help during this first attempt. Tell me when you think you are done.”

The tester completes these tasks:

1. Open the live HTTPS URL from the QR code or link.
2. Read the built-in **How to Measure Your Smash** guide.
3. Record or select a 2–5 second smash video and upload it.
4. Use either **Reference object** or **Shuttlecock only** calibration, then save a scale.
5. Mark Point 1 immediately after impact and Point 2 2–5 frames later.
6. Calculate and read a speed result in km/h and m/s.
7. Complete the survey below.

### Pass/fail rule

**Pass:** On the first attempt, without verbal intervention, the tester reaches a result screen showing both km/h and m/s and does not encounter a blocking error.

**Partial:** The tester reaches a result only after a non-blocking retry, or gets a result but shows a clear misunderstanding of calibration/frame selection.

**Fail:** The tester cannot reach a valid result without observer assistance, gives up, or hits a blocking technical issue.

## Observation checklist (one per player)

| Field | Observer record |
|---|---|
| Participant ID | ______________________________ |
| Date / court | ______________________________ |
| Phone model | ______________________________ |
| Operating system / version | ______________________________ |
| Browser / version | ______________________________ |
| Connection (Wi-Fi / 4G / 5G) | ______________________________ |
| Video source (new recording / existing clip) | ______________________________ |
| Video FPS, if known | ______________________________ |
| Calibration mode (reference object / shuttlecock only) | ______________________________ |
| Reference preset or custom length | ______________________________ |
| Started at | ______________________________ |
| Reached result at | ______________________________ |
| Time to completion (minutes:seconds) | ______________________________ |
| First-attempt outcome (Pass / Partial / Fail) | ______________________________ |
| Result shown in km/h and m/s? (Yes / No) | ______________________________ |
| Observer gave zero verbal assistance? (Yes / No) | ______________________________ |
| Errors, retries, or visible confusion | ______________________________ |
| Notes on lighting, blur, or camera angle | ______________________________ |

## Post-test standardized survey (one per player)

**Participant ID:** ____________________  
**Date:** ____________________

### A. Ease of Calibration

How easy was it to choose a calibration mode, tap the reference endpoints, and save the scale?

Circle one:

| Rating | Meaning |
|---:|---|
| 1 | Very Difficult / Confusing |
| 2 | Difficult |
| 3 | Neutral |
| 4 | Easy |
| 5 | Very Easy / Intuitive |

**Your rating (1–5):** ______

What felt clear or confusing about calibration?

____________________________________________________________________________

____________________________________________________________________________

### B. Trustworthiness of Speed Result vs. Perceived Smash Power

How well did the speed result match how powerful the smash felt to you?

Circle one:

| Rating | Meaning |
|---:|---|
| 1 | Completely Unrealistic |
| 2 | Somewhat Doubtful |
| 3 | Neutral |
| 4 | Mostly Accurate |
| 5 | Highly Trustworthy / Matches Perceived Power |

**Your rating (1–5):** ______

Why did the result feel trustworthy or untrustworthy?

____________________________________________________________________________

____________________________________________________________________________

### C. Short feedback

1. What was the easiest part?  
   __________________________________________________________________________

2. What was the hardest part?  
   __________________________________________________________________________

3. What one change would make the app easier to use on your phone?  
   __________________________________________________________________________

4. Did any text, button, or tap target feel too small in bright court lighting?  
   __________________________________________________________________________

## Summarize results after 3+ tests

| Participant | First-attempt outcome | Calibration rating (1–5) | Trust rating (1–5) | Completion time | Main issue / quote |
|---|---|---:|---:|---|---|
| P01 |  |  |  |  |  |
| P02 |  |  |  |  |  |
| P03 |  |  |  |  |  |
| P04 (optional) |  |  |  |  |  |
| P05 (optional) |  |  |  |  |  |

Calculate the pass rate as `number of Pass results ÷ total participants × 100`. Report the median completion time and the average rating for each survey item. Treat repeated comments—such as trouble seeing the shuttlecock, uncertainty about calibration, or a slow upload—as the highest-priority design fixes before a larger test.
