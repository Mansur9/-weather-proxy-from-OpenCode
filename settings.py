from pydantic_settings import BaseSettings, SettingsConfigDict

# Используем BaseSettings для чтения из .env файла
class Settings(BaseSettings):
    # Базовый URL Open-Meteo
    OPEN_METEO_BASE_URL: str = "https://api.open-meteo.com/v1"
    # По умолчанию используем координаты Москвы, как указано в спецификации
    DEFAULT_LATITUDE: float = 41.7151
    DEFAULT_LONGITUDE: float = 44.8271
    
    # Конфигурация для Pydantic (чтобы она знала, как читать .env)
    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()

# В будущем здесь могут быть другие классы настроек
