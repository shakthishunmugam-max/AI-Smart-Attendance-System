"""OpenCV LBPH face recognition. Designed for a controlled, consent-based classroom pilot."""
import os, glob, cv2, numpy as np
from werkzeug.utils import secure_filename
from config import Config
from database import get_db

CASCADE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
MODEL_PATH = os.path.join(Config.MODEL_FOLDER, "lbph.yml")
LABELS_PATH = os.path.join(Config.MODEL_FOLDER, "labels.npy")

def _face_from_image(image_bytes):
    data = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not read image.")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    faces = CASCADE.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(80,80))
    if len(faces) == 0:
        raise ValueError("No face detected. Use a clear, front-facing photo.")
    x,y,w,h = max(faces, key=lambda f: f[2]*f[3])
    face = cv2.resize(gray[y:y+h, x:x+w], (200,200))
    return face

def save_student_face(student_id, file_storage):
    filename = secure_filename(file_storage.filename)
    if not filename:
        raise ValueError("Invalid image filename.")
    face = _face_from_image(file_storage.read())
    student_dir = os.path.join(Config.UPLOAD_FOLDER, str(student_id))
    os.makedirs(student_dir, exist_ok=True)
    cv2.imwrite(os.path.join(student_dir, "face_1.png"), face)

def train_model():
    if not hasattr(cv2, "face"):
        raise RuntimeError("OpenCV contrib module missing. Install opencv-contrib-python, not opencv-python.")
    faces, labels = [], []
    for folder in glob.glob(os.path.join(Config.UPLOAD_FOLDER, "*")):
        if not os.path.isdir(folder) or not os.path.basename(folder).isdigit():
            continue
        sid = int(os.path.basename(folder))
        for path in glob.glob(os.path.join(folder, "*.png")):
            img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                faces.append(cv2.resize(img, (200,200)))
                labels.append(sid)
    os.makedirs(Config.MODEL_FOLDER, exist_ok=True)
    if not faces:
        for p in [MODEL_PATH, LABELS_PATH]:
            if os.path.exists(p): os.remove(p)
        return
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.train(faces, np.array(labels, dtype=np.int32))
    recognizer.save(MODEL_PATH)
    np.save(LABELS_PATH, np.array(sorted(set(labels)), dtype=np.int32))

def recognize_faces(file_storage, threshold=65):
    if not hasattr(cv2, "face"):
        raise RuntimeError("OpenCV contrib module missing. Install opencv-contrib-python.")
    if not os.path.exists(MODEL_PATH):
        raise ValueError("No trained model yet. Register students first.")
    frame = cv2.imdecode(np.frombuffer(file_storage.read(), np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Invalid camera frame.")
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    detected = CASCADE.detectMultiScale(gray, 1.15, 5, minSize=(80,80))
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(MODEL_PATH)
    ids = set()
    for x,y,w,h in detected:
        face = cv2.resize(gray[y:y+h, x:x+w], (200,200))
        label, confidence = recognizer.predict(face)
        # LBPH confidence is a distance: lower is better. Tune threshold with real pilot data.
        if confidence <= threshold:
            ids.add(int(label))
    return list(ids)
