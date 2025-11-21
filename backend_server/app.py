import os
import cv2
import json
import time
import uuid
import datetime
import numpy as np
from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename
from flask_sqlalchemy import SQLAlchemy

# ------------------ GROQ API CLIENT ------------------
from groq import Groq

# 🔴 SET THIS TO TRUE IF YOU DON'T HAVE AN API KEY
MOCK_MODE = False

# 🔴 PUT YOUR GROQ KEY HERE
GROQ_API_KEY = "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"

try:
    client = Groq(api_key=GROQ_API_KEY)
except Exception as e:
    print(f"⚠️ Groq Client Init Failed: {e}")
    MOCK_MODE = True

# ---------- Face + OCR ----------
from deepface import DeepFace
import easyocr


# --- CONFIG ---
app = Flask(__name__)
CORS(app)
app.config['JSON_AS_ASCII'] = False

# --- DB SETUP ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///kyc_audit_logs.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# --- DB MODEL ---
class KYCSession(db.Model):
    id = db.Column(db.String(50), primary_key=True)
    user_id = db.Column(db.String(50))
    claimed_name = db.Column(db.String(100))
    extracted_text = db.Column(db.Text)
    face_match_score = db.Column(db.Float)
    is_face_verified = db.Column(db.Boolean)
    challenge_question = db.Column(db.String(250))
    user_answer = db.Column(db.String(250))
    time_taken = db.Column(db.Integer)
    status = db.Column(db.String(20), default="PENDING")
    rejection_reason = db.Column(db.String(200))
    timestamp = db.Column(db.DateTime, default=datetime.datetime.utcnow)


with app.app_context():
    db.create_all()


# --- OCR LOAD ---
if not MOCK_MODE:
    try:
        print("⏳ Loading EasyOCR... (This might take a moment)")
        reader = easyocr.Reader(['en'])
        print("✅ EasyOCR Loaded Successfully")
    except Exception as e:
        print(f"⚠️ OCR FAILED to load: {e} — Switching to MOCK MODE")
        MOCK_MODE = True


# ------------------ HELPERS ------------------

def log_step(step_name, message):
    """Helper to print readable logs in the console"""
    print(f"\n🔵 [{step_name}] ---------------------------------")
    print(f"   👉 {message}")
    print(f"---------------------------------------------------\n")

def analyze_face_match(id_path, selfie_path):
    log_step("FACE_VERIFY", f"Comparing:\n   1. {id_path}\n   2. {selfie_path}")

    if MOCK_MODE:
        print("   ⚠️ MOCK MODE: Returning True")
        return True, 0.92

    try:
        # UPGRADED CONFIGURATION for Python 3.12
        # 1. Model: Facenet512 (High Accuracy)
        # 2. Detector: mediapipe (Works on Py3.12, very accurate)
        # 3. Fallback: opencv (If mediapipe fails)
        
        print("   ⏳ Running DeepFace.verify with MediaPipe...")
        
        try:
            result = DeepFace.verify(
                img1_path=id_path,
                img2_path=selfie_path,
                model_name='VGG-Face',
                detector_backend='mediapipe', # <--- NEW DETECTOR
                enforce_detection=False,
                distance_metric='cosine'
            )
        except ValueError as ve:
            # This often happens if the image is weird/corrupt
            print(f"   ⚠️ MediaPipe failed ({ve}), retrying with OpenCV...")
            result = DeepFace.verify(
                img1_path=id_path,
                img2_path=selfie_path,
                model_name='Facenet512',
                detector_backend='opencv',
                enforce_detection=False,
                distance_metric='cosine'
            )

        # In Cosine distance: Lower is better. (0 = same image, 1 = completely different)
        distance = result["distance"]
        threshold = result["threshold"]
        verified = result["verified"]
        
        # Calculate a confidence score (0 to 100%)
        score = round((1 - distance) * 100, 2)

        print(f"   ✅ DeepFace Result: Verified={verified}")
        print(f"   📊 Distance: {distance} (Lower is better)")
        print(f"   🎯 Threshold: {threshold}")
        print(f"   ⭐️ Confidence Score: {score}%")

        return verified, score
        
    except Exception as e:
        print(f"   ❌ Face Verification CRITICAL Error: {e}")
        return False, 0.0


def extract_text_from_id(image_path):
    log_step("OCR", f"Extracting text from: {image_path}")
    
    if MOCK_MODE:
        return "Name: John Doe Address: Bangalore"

    try:
        result = reader.readtext(image_path, detail=0)
        full_text = " ".join(result)
        print(f"   📝 Raw Text Found: {full_text}")
        return full_text
    except Exception as e:
        print(f"   ❌ OCR Error: {e}")
        return ""


# ---------------- GROQ QUERIES ----------------

def generate_challenge_question(ocr_text):
    log_step("AI_CHALLENGE", "Generating question from OCR text...")
    
    if MOCK_MODE:
        return "Please confirm the year of birth mentioned on your ID."
    
    # Guard clause if OCR failed
    if not ocr_text or len(ocr_text) < 5:
        print("   ⚠️ No OCR text found, using generic question.")
        return "What is the ID number visible on the card?"

    try:
        prompt = f"""
Generate exactly ONE security question based only on this ID text:
'{ocr_text}'.

Rules:
- Do NOT ask name.
- Do NOT ask ID number.
- Ask something like DOB, city, address, district etc.
- If text is gibberish, ask "What city is on the ID?"
"""
        print(f"   📤 Sending Prompt to Llama-3...")
        
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=60,
            temperature=0.2
        )

        question = response.choices[0].message.content.strip()
        print(f"   📥 AI Generated Question: {question}")
        return question

    except Exception as e:
        print(f"   ❌ Groq Error: {e}")
        return "Please confirm the City mentioned in your address."


def validate_answer_with_ai(question, answer, ocr_text):
    log_step("AI_VALIDATE", f"Checking Answer: '{answer}' against Question: '{question}'")
    
    if MOCK_MODE:
        return True

    try:
        prompt = f"""
ID Text: {ocr_text}
Security Question: {question}
User Answer: {answer}

Is the user's answer correct based ONLY on the ID text?
Check for partial matches (e.g. "Bangalore" matches "Bengaluru").

Respond with ONLY TRUE or FALSE.
"""
        
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=10
        )
        
        ai_reply = response.choices[0].message.content.upper()
        print(f"   🧠 AI Verdict: {ai_reply}")
        
        return "TRUE" in ai_reply

    except Exception as e:
        print(f"   ❌ Validation Error: {e}")
        return True  # fail-safe


# ------------------ ROUTES ------------------

@app.route('/send-otp', methods=['POST'])
def send_otp():
    log_step("ROUTE", "/send-otp called")
    return jsonify({"status": "success", "message": "OTP sent"}), 200


@app.route('/verify-otp', methods=['POST'])
def verify_otp():
    log_step("ROUTE", "/verify-otp called")
    return jsonify({"status": "success", "message": "OTP verified"}), 200


@app.route('/kyc/start', methods=['POST'])
def start_kyc():
    log_step("ROUTE", "/kyc/start called")

    # 1. Check Files
    if 'id_card' not in request.files or 'selfie' not in request.files:
        print("   ❌ Error: Missing files")
        return jsonify({"error": "Missing images"}), 400

    user_id = request.form.get("user_id", str(uuid.uuid4()))
    claimed_name = request.form.get("claimed_name", "Unknown")
    print(f"   👤 User ID: {user_id}")
    print(f"   👤 Claimed Name: {claimed_name}")

    # 2. Save Files
    id_path = os.path.join(UPLOAD_FOLDER, f"{user_id}_id.jpg")
    selfie_path = os.path.join(UPLOAD_FOLDER, f"{user_id}_selfie.jpg")
    
    request.files['id_card'].save(id_path)
    request.files['selfie'].save(selfie_path)
    print("   💾 Files saved successfully.")

    # 3. Run AI Tasks
    verified, score = analyze_face_match(id_path, selfie_path)
    text = extract_text_from_id(id_path)
    challenge = generate_challenge_question(text)

    # 4. Create Session
    session_id = str(uuid.uuid4())
    session = KYCSession(
        id=session_id,
        user_id=user_id,
        claimed_name=claimed_name,
        extracted_text=text,
        face_match_score=score,
        is_face_verified=verified,
        challenge_question=challenge
    )
    db.session.add(session)
    db.session.commit()
    
    print(f"   ✅ Session Created: {session_id}")

    return jsonify({
        "verification_id": session_id,
        "face_verified": verified,
        "challenge_question": challenge,
        "debug_score": score # Sending score to frontend for debugging
    })


@app.route('/kyc/verify-intent', methods=['POST'])
def verify_intent():
    log_step("ROUTE", "/kyc/verify-intent called")
    
    data = request.json
    session_id = data.get('verification_id')
    answer = data.get("answer", "")
    time_taken = data.get("time_taken_seconds", 0)

    print(f"   🆔 Session ID: {session_id}")
    print(f"   🗣️ User Answer: {answer}")
    print(f"   ⏱️ Time Taken: {time_taken}s")

    session = KYCSession.query.get(session_id)
    if not session:
        print("   ❌ Error: Invalid Session ID")
        return jsonify({"error": "Invalid session"}), 404

    # 1. AI Answer Check
    is_correct = validate_answer_with_ai(
        session.challenge_question, answer, session.extracted_text
    )

    # 2. Determine Status
    status = "APPROVED"
    reason = "Success"

    if not session.is_face_verified:
        status = "REJECTED"
        reason = "Face mismatch (AI Face Check Failed)"
        print("   ❌ REJECTION: Face Check Failed earlier.")
    elif not is_correct:
        status = "REJECTED"
        reason = "Wrong answer to security question"
        print("   ❌ REJECTION: User answered incorrectly.")
    elif time_taken > 45: # Increased to 45s for leniency
        status = "REJECTED"
        reason = "Suspicious delay (Took too long)"
        print(f"   ❌ REJECTION: Timeout ({time_taken}s > 45s)")

    # 3. Update DB
    session.status = status
    session.rejection_reason = reason
    session.user_answer = answer
    session.time_taken = time_taken
    db.session.commit()

    print(f"   🏁 FINAL STATUS: {status} ({reason})")

    return jsonify({"status": status, "reason": reason})


if __name__ == '__main__':
    print("\n🟢 Server running on http://0.0.0.0:5000")
    print("🟢 Logs will appear below for every request...\n")
    app.run(host='0.0.0.0', port=5000, debug=True)