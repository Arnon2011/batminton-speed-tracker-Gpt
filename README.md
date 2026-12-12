# Badminton Smash Speed Analyzer

A free-to-host Streamlit web app that estimates a badminton smash’s immediate post-impact speed from a short, side-view clip. It is now designed as a **landscape-first workspace**: on a phone, turn sideways for a wider tap canvas and paired Point 1 / Point 2 views. Narrow screens automatically stack those panels.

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

## What the app does

- Accepts MP4, AVI, and MOV clips up to 200 MB.
- Gives courtside recording instructions and uses high-contrast dark mode with 21 px minimum text.
- Extracts reduced-size temporary JPEG frames from a `NamedTemporaryFile`, then deletes the original video immediately. The extracted frames are deleted when the player starts over or loads another clip.
- Supports custom length plus one-tap 1.00 m, 0.675 m racket, and 0.066 m shuttlecock-feather presets.
- Gives progress feedback while uploading, extracting frames, calibrating, tracking, and calculating velocity.
- Shows km/h and m/s, explains the physics, and includes a troubleshooting matrix.

The result is a training estimate, not a certified measurement. For the best result, the reference object and shuttlecock need to be in the same side-view plane.

## Deploy free with GitHub and Streamlit Community Cloud

1. Create a public GitHub repository named `badminton-smash-speed-analyzer`.
2. Upload the complete contents of this folder, including `.streamlit/config.toml`.
3. Visit [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
4. Select **Create app**, choose your repository and `main` branch, and set the main file path to `streamlit_app.py`.
5. Select **Deploy**. Streamlit installs the Python packages in `requirements.txt` and video support packages in `packages.txt`.
6. Copy the public HTTPS URL (for example, `https://your-app-name.streamlit.app`) and open it on a phone.
7. For the best experience at court, rotate the phone into landscape before choosing calibration and shuttlecock points.

### QR code for courtside testing

Open the public Streamlit URL in desktop Chrome. Use the address-bar **Share** menu, choose **Create QR code**, and download the QR image. Test it with a phone camera before the session and keep the written URL beside it as a backup.

## User Testing & Evaluation Protocol

Run this protocol with at least **three independent badminton players** using their own phones. The aim is to measure whether the built-in instructions work without coaching.

### Preparation

- Give each participant an anonymous ID (P01, P02, P03), rather than collecting unnecessary personal details.
- Ask them to use a phone browser in landscape, bright lighting, a stable side-view camera, and a 2–5 second clip.
- Have a 1.0 m reference object or racket available. Shuttlecock-only calibration is allowed if no object is available.
- Share the public app URL or QR code. The observer may watch and take notes but must not give instructions during the first attempt.
- Use only videos a player is allowed to upload and share. Keep phones and tripods safely outside the playing area.

### Unassisted task benchmark

Read this once to each player:

> “Please open this link on your phone. Using only the instructions in the app, record or choose a short smash video, calibrate it, mark the two shuttlecock points, and get a speed result. I cannot help during your first attempt. Tell me when you are finished.”

The player must:

1. Open the app and read the on-screen instructions.
2. Upload or record a short smash clip.
3. Calibrate with either a reference object or shuttlecock-only method.
4. Mark Point 1 after impact and Point 2 two to five frames later.
5. Calculate a result that shows both km/h and m/s.
6. Complete the survey below.

**Pass:** first attempt reaches a km/h and m/s result with no verbal help.  
**Partial:** result is reached after a non-blocking retry or a clear misunderstanding.  
**Fail:** the participant cannot obtain a valid result without assistance or encounters a blocking error.

### Observation checklist

| Field | Record |
|---|---|
| Participant ID | ______________________________ |
| Date / court | ______________________________ |
| Phone model | ______________________________ |
| OS and browser | ______________________________ |
| Connection (Wi-Fi / 4G / 5G) | ______________________________ |
| Video source (new / existing) | ______________________________ |
| Video FPS, if known | ______________________________ |
| Calibration mode | ______________________________ |
| Preset or custom reference | ______________________________ |
| Started at / result at | ______________________________ |
| Time to completion | ______________________________ |
| First-attempt outcome (Pass / Partial / Fail) | ______________________________ |
| Both km/h and m/s visible? | Yes / No |
| Zero verbal assistance given? | Yes / No |
| Errors, retries, or confusion | ______________________________ |
| Lighting / blur / camera-angle notes | ______________________________ |

### Post-test survey

**Participant ID:** ____________________  
**Date:** ____________________

#### A. Ease of Calibration

How easy was it to choose a calibration method, tap the endpoints, and save the scale?

| Rating | Meaning |
|---:|---|
| 1 | Very Difficult / Confusing |
| 2 | Difficult |
| 3 | Neutral |
| 4 | Easy |
| 5 | Very Easy / Intuitive |

**Rating (1–5):** ______

What felt clear or confusing?  
____________________________________________________________________________

#### B. Trustworthiness of Speed Result vs. Perceived Smash Power

How well did the result match how powerful the smash felt?

| Rating | Meaning |
|---:|---|
| 1 | Completely Unrealistic |
| 2 | Somewhat Doubtful |
| 3 | Neutral |
| 4 | Mostly Accurate |
| 5 | Highly Trustworthy / Matches Perceived Power |

**Rating (1–5):** ______

Why did the result feel trustworthy or untrustworthy?  
____________________________________________________________________________

#### C. Short feedback

1. Easiest part: ____________________________________________________________
2. Hardest part: ___________________________________________________________
3. One change that would make the app easier on a phone: _____________________
4. Were any controls hard to see or tap in court lighting? ____________________

### Results summary

| Participant | Outcome | Calibration (1–5) | Trust (1–5) | Completion time | Main issue |
|---|---|---:|---:|---|---|
| P01 |  |  |  |  |  |
| P02 |  |  |  |  |  |
| P03 |  |  |  |  |  |
| P04 (optional) |  |  |  |  |  |

Calculate pass rate as `Pass results ÷ all participants × 100`. Report the median completion time and average rating for each survey question. Repeated issues—especially calibration confusion, a hard-to-see shuttlecock, or slow upload—should be fixed before a larger test.
