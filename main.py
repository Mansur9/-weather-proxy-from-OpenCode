from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
import httpx
import asyncio
from settings import settings

# ----------------------------------------------------------------------
# 1. МОДЕЛИ ДАННЫХ (Для стандартизации и валидации)
# ----------------------------------------------------------------------

class CurrentWeather(BaseModel):
    temperature_2m: float = Field(..., description="Температура на 2м")
    wind_speed_10m: float = Field(..., description="Скорость ветра на 10м")

class NormalizedWeather(BaseModel):
    latitude: float
    longitude: float
    temperature: float
    wind_speed: float
    source: str = "open-meteo"

class ForecastItem(BaseModel):
    time: str
    temperature: float
    weathercode: int
    uv: float

class ForecastResponse(BaseModel):
    latitude: float
    longitude: float
    days: int
    forecast: list[ForecastItem]

# ----------------------------------------------------------------------
# 2. ИНСТАНЦИИ И НАСТРОЙКА
# ----------------------------------------------------------------------

app = FastAPI(title="Weather Proxy API", version="1.0")
http_client = httpx.AsyncClient(timeout=30.0)

@app.on_event("shutdown")
async def shutdown_event():
    await http_client.aclose()

# ----------------------------------------------------------------------
# 3. ЭНДПОИНТЫ
# ----------------------------------------------------------------------

@app.get("/health")
async def health_check():
    return {"status": "ok"}

@app.get("/")
async def root():
    return {"message": "Welcome to the weather-proxy API! Available endpoints: /health, /weather, /forecast"}


@app.get("/weather", response_model=NormalizedWeather)
async def get_weather(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180)
):
    """
    Получает текущую погоду, проксирует Open-Meteo и нормализует ответ.
    """
    
    # Формирование запроса к Open-Meteo
    url = f"{settings.OPEN_METEO_BASE_URL}/forecast?latitude={latitude}&longitude={longitude}&current=temperature_2m,wind_speed_10m"
    
    try:
        response = await http_client.get(url)
        response.raise_for_status() # Проверяет 4xx/5xx ответы
        data = response.json()
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"External API error: {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail="External API is unavailable or timed out.")

    # 3.1. Нормализация ответа
    try:
        current_data = data['current']
        return NormalizedWeather(
            latitude=latitude,
            longitude=longitude,
            temperature=current_data['temperature_2m'],
            wind_speed=current_data['wind_speed_10m']
        )
    except (KeyError, TypeError):
        raise HTTPException(status_code=500, detail="Received an unexpected format from the external weather service.")


@app.get("/forecast", response_model=ForecastResponse)
async def get_forecast(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    days: int = Query(..., ge=1, le=7)
):
    """
    Получает прогноз на N дней.
    """
    # Формирование запроса к Open-Meteo
    url = f"{settings.OPEN_METEO_BASE_URL}/forecast?latitude={latitude}&longitude={longitude}&daily=temperature_2m,weathercode,uv&days={days}"
    
    try:
        response = await http_client.get(url)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"External API error: {e.response.status_code}")
    except httpx.RequestError as e:
        raise HTTPException(status_code=503, detail="External API is unavailable or timed out.")

    # 3.2. Нормализация ответа
    try:
        daily_data = data['daily']
        forecast = []
        
        # Итерация по количеству запрошенных дней
        for i in range(days):
            time_key = f"time_{i}"
            if time_key not in daily_data:
                 raise KeyError(f"Missing data for day {i+1}")
            
            forecast.append(ForecastItem(
                time=daily_data[time_key],
                temperature=daily_data['temperature_2m'][i],
                weathercode=daily_data['weathercode'][i],
                uv=daily_data['uv'][i]
            ))
            
        return ForecastResponse(
            latitude=latitude,
            longitude=longitude,
            days=days,
            forecast=forecast
        )
    except (KeyError, IndexError) as e:
        raise HTTPException(status_code=500, detail=f"Received an unexpected format from the external weather service: {e}")