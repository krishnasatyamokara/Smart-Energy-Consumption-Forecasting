from flask import Flask, jsonify, request, render_template, Response
from ml import engine as E

app = Flask(__name__)
E.ensure_models()

@app.get("/")
def index(): return render_template("index.html")
@app.get("/api/summary")
def summary(): return jsonify(E.summary())
@app.get("/api/consumption")
def consumption():
    dev = request.args.get("device", "all")
    if dev != "all" and dev not in E.data()["wide"].columns: return jsonify(error="unknown device"), 404
    return jsonify(E.consumption(request.args.get("period", "daily"), dev))
@app.get("/api/heatmap")
def heatmap(): return jsonify(E.heatmap())
@app.get("/api/devices")
def devices(): return jsonify(E.devices())
@app.get("/api/forecast")
def forecast(): return jsonify(E.forecast(max(1, min(int(request.args.get("hours", 24)), 168))))
@app.get("/api/models")
def models(): return jsonify(E.S["results"])
@app.post("/api/predict")
def predict():
    b = request.get_json(force=True)
    return jsonify(E.predict_single(float(b.get("recent_kwh", 1.5)), int(b.get("hour", 12)) % 24, bool(b.get("weekend", False))))
@app.get("/api/suggestions")
def suggestions(): return jsonify(E.suggestions())
@app.get("/api/live")
def live(): return jsonify(E.live())
@app.post("/api/ingest")                     # hook for real IoT sensors: {"device": "...", "watts": 1200}
def ingest():
    b = request.get_json(force=True); E.ingest(b["device"], b["watts"]); return jsonify(ok=True)
@app.get("/plot/devices.png")
def plot(): return Response(E.device_plot_png(request.args.get("theme", "dark") == "dark"), mimetype="image/png")

if __name__ == "__main__":
    app.run(debug=False, port=5000)
