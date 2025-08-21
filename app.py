from flask import Flask, render_template, Response
import cv2, time, requests

app = Flask(__name__)

# -----------------------------
# DATABASE คน
# -----------------------------
PERSON_DB = {
    "c": {"name": "ธันวา เงินมา", "age": 17,
          "location": "https://www.google.com/maps?q=Bangkok",
          "image": "/static/profiles/thunwa.jpg"},
    "thiw": {"name": "ทิวทัศน์ กันธรรม", "age": 17,
             "location": "https://www.google.com/maps?q=Chiang+Mai",
             "image": "/static/profiles/thiw.jpg"},
    "sun": {"name": "โยธิน ยอดออน", "age": 17,
            "location": "https://www.google.com/maps?q=Phuket",
            "image": "/static/profiles/sun.jpg"},
    "mo": {"name": "อาภัสรา ขาเหล็ก", "age": 16,
           "location": "https://www.google.com/maps?q=Nonthaburi",
           "image": "/static/profiles/mo.jpg"},
    "khao": {"name": "ธมนวรรณ ขันหลวง", "age": 18,
             "location": "https://www.google.com/maps?q=Khon+Kaen",
             "image": "/static/profiles/khao.jpg"}
}

# -----------------------------
# TELEGRAM CONFIG
# -----------------------------
TELEGRAM_TOKEN = "7751903132:AAH2BIwLjsN6FaCCsrl1knF9qmRvm1HBwBE"
TELEGRAM_CHAT_ID = "-1003019077245"

# -----------------------------
# Roboflow API
# -----------------------------
ROBOFLOW_URL = "https://serverless.roboflow.com/sood-tay-leaw-look-e-kee-pae-usctw/1?api_key=iJWOMSTd96JYHgrXMHB2"

# -----------------------------
# GLOBAL VAR
# -----------------------------
cap = cv2.VideoCapture(0)
DETECT_INTERVAL = 5
SEND_DELAY = 120
last_detect_time = 0
detected_person = None
seen_ids = set()
scanning = True
start_time = time.time()
telegram_sent = False

# -----------------------------
# ฟังก์ชันจำลองตรวจจับ
# -----------------------------
def classify_frame(frame):
    try:
        _, buffer = cv2.imencode('.jpg', frame)
        files = {"file": ("frame.jpg", buffer.tobytes(), "image/jpeg")}
        res = requests.post(ROBOFLOW_URL, files=files)
        result = res.json()
        if "predictions" in result and len(result["predictions"])>0:
            pred_class = result["predictions"][0]["class"].lower()
            confidence = result["predictions"][0]["confidence"]
            return pred_class, confidence
    except Exception as e:
        print("Roboflow Error:", e)
    return None, None

# -----------------------------
# ส่ง Telegram
# -----------------------------
def send_telegram(missing):
    for pid in missing:
        p = PERSON_DB[pid]
        msg = f"❗ ผู็สูญหาย: {p['name']}\nอายุ: {p['age']}\nพิกัด: {p['location']}"
        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        requests.post(url, data={"chat_id": TELEGRAM_CHAT_ID, "text": msg})

# -----------------------------
# GENERATE VIDEO
# -----------------------------
def generate_frames():
    global last_detect_time, detected_person, scanning, seen_ids, telegram_sent

    while True:
        success, frame = cap.read()
        if not success:
            continue  # ป้องกันกล้องค้าง

        frame = cv2.flip(frame, 1)
        now = time.time()

        # ตรวจจับทุก DETECT_INTERVAL
        if scanning and now - last_detect_time > DETECT_INTERVAL:
            last_detect_time = now
            pred_class, confidence = classify_frame(frame)
            if pred_class and pred_class in PERSON_DB:
                detected_person = {
                    "id": pred_class,
                    "name": PERSON_DB[pred_class]["name"],
                    "age": PERSON_DB[pred_class]["age"],
                    "location": PERSON_DB[pred_class]["location"],
                    "image": PERSON_DB[pred_class]["image"],
                    "confidence": f"{confidence*100:.1f}%"
                }
                seen_ids.add(pred_class)

        # overlay ข้อมูลบน video
        if detected_person:
            text = f"{detected_person['name']} ({detected_person['confidence']})"
            cv2.putText(frame, text, (10,30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)

        # encode
        _, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

# -----------------------------
# ROUTES
# -----------------------------
@app.route('/')
def index():
    return render_template("index.html")

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/get_result')
def get_result():
    global detected_person, scanning, seen_ids, telegram_sent
    elapsed = int(time.time() - start_time)
    countdown = max(0, SEND_DELAY - elapsed)
    missing_ids = [pid for pid in PERSON_DB if pid not in seen_ids]

    # ส่ง Telegram เมื่อครบเวลา
    if countdown == 0 and missing_ids and not telegram_sent:
        send_telegram(missing_ids)
        telegram_sent = True

    missing_data = [PERSON_DB[pid] for pid in missing_ids]

    return {
        "result": detected_person,
        "scanning": scanning,
        "missing": missing_data,
        "elapsed_scan": elapsed,
        "countdown": countdown
    }


# -----------------------------
# RUN
# -----------------------------
if __name__ == "__main__":
    app.run(debug=True)















