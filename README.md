# AI Smart Attendance System (Flask + SQLite)

A local classroom-pilot starter project with student enrollment, consent capture, OpenCV face recognition (LBPH), manual attendance fallback, SQLite storage, attendance analytics, and CSV export.

## 1. Requirements
- Windows 10/11, macOS, or Linux
- Python 3.10–3.12 recommended
- Webcam
- A virtual environment

## 2. Install and run (Windows PowerShell)
```powershell
cd AI_Smart_Attendance_Flask
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

Default local demo login:
- Username: `admin`
- Password: `ChangeMe123!`

Change the default password before real use. This starter is intended for local testing, not public internet deployment.

## 3. Main workflow
1. Sign in.
2. Open Students and register a student. Upload a clear, front-facing face photo and tick the consent checkbox.
3. The app trains the LBPH model.
4. Open Camera, allow browser camera access, and click Start camera / Scan frame.
5. Use Manual Attendance if recognition fails or a student opts out.
6. Open Reports or download the CSV export.

## 4. Architecture
- `app.py`: Flask routes, dashboard, attendance workflow, CSV export
- `database.py`: SQLite schema and connection
- `vision.py`: face detection, enrollment image processing, LBPH training and recognition
- `templates/`: responsive web pages
- `static/`: CSS and browser camera script
- `dataset/<student_id>/`: normalized face image used by the model
- `models/`: trained LBPH model files

## 5. Recognition limitations
This is a prototype, not an identity-verification or anti-spoofing system. Haar + LBPH can produce false matches and may perform poorly with lighting, pose, camera quality, or similar-looking faces. The default confidence threshold is conservative but must be calibrated with a consented test set. The camera scan sends a frame to the Flask server; recognition runs locally on the server. It does not implement liveness detection. Do not use it as the sole attendance authority.

## 6. Privacy and security before deployment
- Obtain informed, revocable consent and provide a non-biometric attendance route.
- Limit access to authorized staff; use HTTPS and strong authentication before deployment.
- Set a retention/deletion policy for biometric templates and attendance data.
- Protect backups and the SQLite database; never commit dataset, model, database, or secrets.
- Add CSRF protection, rate limits, audit logging, and role-based access before production.
- Follow applicable institutional rules and local privacy law.

## 7. Troubleshooting
- `cv2.face` missing: uninstall `opencv-python` and install `opencv-contrib-python` in the same environment.
- Browser camera unavailable: use `http://127.0.0.1:5000` locally and grant camera permission. Remote hosting requires HTTPS.
- No face detected: upload a well-lit, front-facing image with one person.
- False recognition: collect more varied consented samples per person, tune threshold, or switch to a stronger embedding model with appropriate evaluation.
