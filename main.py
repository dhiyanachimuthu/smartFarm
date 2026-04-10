from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import requests
import random

app = FastAPI(title="Agriculture Advisory API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── STATIC DATA ─────────────────────────────────────────────
CROP_MAP = {
    "clay":  "Rice",
    "sandy": "Groundnut",
    "loamy": "Wheat",
}

MARKET_PRICES = {
    "Rice":      {"price": 2200, "unit": "₹/quintal"},
    "Groundnut": {"price": 5800, "unit": "₹/quintal"},
    "Wheat":     {"price": 2150, "unit": "₹/quintal"},
}

CROP_PRICE_COMPARISON = {
    "Rice":      [2000, 2100, 2150, 2180, 2200],
    "Groundnut": [5400, 5500, 5600, 5700, 5800],
    "Wheat":     [1950, 2000, 2050, 2100, 2150],
}

# ── MODELS ──────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    location: str
    soil_type: str

# ── WEATHER (UPDATED - REAL DATA, NO API KEY) ───────────────
def fetch_weather(location: str) -> dict:
    try:
        # Step 1: Convert city → lat/lon
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={location}"
        geo_res = requests.get(geo_url, timeout=5).json()

        if "results" not in geo_res:
            raise Exception("Location not found")

        lat = geo_res["results"][0]["latitude"]
        lon = geo_res["results"][0]["longitude"]

        # Step 2: Fetch weather
        weather_url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lat}&longitude={lon}"
            f"&current_weather=true"
            f"&hourly=relativehumidity_2m,precipitation"
        )

        weather_res = requests.get(weather_url, timeout=5).json()

        temperature = weather_res["current_weather"]["temperature"]
        humidity = weather_res["hourly"]["relativehumidity_2m"][0]
        rainfall = weather_res["hourly"]["precipitation"][0]

        # Trend generation
        trend = [round(temperature + random.uniform(-2, 2), 1) for _ in range(4)]
        trend.append(round(temperature, 1))

        return {
            "temperature": round(temperature, 1),
            "humidity": humidity,
            "rainfall": round(rainfall, 2),
            "temp_trend": trend,
            "source": "live",
        }

    except Exception:
        # Fallback (safe)
        base = 30.0
        trend = [round(base + random.uniform(-2, 2), 1) for _ in range(4)]
        trend.append(base)

        return {
            "temperature": base,
            "humidity": 65,
            "rainfall": 0.0,
            "temp_trend": trend,
            "source": "fallback",
        }

# ── LOGIC ──────────────────────────────────────────────────
def get_advice(temperature: float, rainfall: float) -> str:
    if rainfall > 0:
        return "Rain detected — avoid irrigation today to prevent waterlogging."
    if temperature > 35:
        return "High temperature alert — irrigate your crops in the early morning or evening."
    return "Conditions are stable — maintain normal farming practices."

def get_explanation(crop: str, soil_type: str, temperature: float,
                   humidity: float, rainfall: float) -> str:
    rain_note = (
        f"with {rainfall} mm of recent rainfall" if rainfall > 0
        else "with no recent rainfall"
    )
    return (
        f"{crop} is recommended because your {soil_type} soil provides the ideal "
        f"structure for its root system. Current conditions — {temperature}°C, "
        f"{humidity}% humidity, {rain_note} — are {'favourable' if temperature <= 35 else 'manageable'} "
        f"for {crop} cultivation. {crop} thrives in these conditions and offers "
        f"a strong market price in your region."
    )

def build_price_data(crop: str) -> list:
    return [
        {"crop": c, "prices": CROP_PRICE_COMPARISON[c], "highlight": c == crop}
        for c in CROP_PRICE_COMPARISON
    ]

# ── API ────────────────────────────────────────────────────
@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    if not req.location or not req.location.strip():
        raise HTTPException(status_code=400, detail="Location cannot be empty.")

    soil = req.soil_type.strip().lower()
    if soil not in CROP_MAP:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid soil type '{req.soil_type}'. Choose: clay, sandy, loamy.",
        )

    weather = fetch_weather(req.location.strip())
    crop = CROP_MAP[soil]
    price_info = MARKET_PRICES[crop]

    advice = get_advice(weather["temperature"], weather["rainfall"])
    explanation = get_explanation(
        crop, soil, weather["temperature"], weather["humidity"], weather["rainfall"]
    )

    return {
        "crop": crop,
        "temperature": weather["temperature"],
        "humidity": weather["humidity"],
        "rainfall": weather["rainfall"],
        "price": price_info["price"],
        "price_unit": price_info["unit"],
        "advice": advice,
        "explanation": explanation,
        "temp_trend": weather["temp_trend"],
        "price_data": build_price_data(crop),
        "data_source": weather["source"],
    }

# ── RUN ────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)