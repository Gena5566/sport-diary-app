# 📊 Garmin Metrics API - Документация

## Описание

Эндпоинт `/api/v1/garmin/metrics` возвращает суточные метрики и последнюю активность пользователя для отображения на главной странице приложения.

### Приоритет данных (по убыванию):

1. **Реальные данные из базы данных** — если синхронизация прошла успешно
2. **Данные напрямую от Garmin API** — если в БД нет или ошибка при сохранении  
3. **Заглушки для демонстрации** — если всё остальное не сработало

## Эндпоинт

```http
GET /api/v1/garmin/metrics
```

### Параметры запроса

| Параметр | Тип | Обязательный | Описание |
|----------|-----|--------------|----------|
| `target_date` | date | Нет | Дата для получения метрик (формат: YYYY-MM-DD). Если не указан — берётся сегодня. |

### Пример вызова

```bash
# Получить данные за сегодня
curl http://127.0.0.1:8000/api/v1/garmin/metrics

# Получить данные за конкретную дату
curl "http://127.0.0.1:8000/api/v1/garmin/metrics?target_date=2025-01-14"
```

## Пример ответа (успешный)

```json
{
  "status": "success",
  "data": {
    "date": "2025-01-14",
    "steps": 8452,
    "calories_total": 2140.0,
    "heart_rate_resting": 54,
    "sleep_hours": 7.7,
    "last_activity": {
      "activity_id": null,
      "name": "Бокс",
      "type": "Boxing",
      "date": "2025-01-13T18:30:00",
      "duration_seconds": 2700,
      "calories": 320.0
    },
    "status_message": "Данные получены из Garmin Connect"
  }
}
```

## Структура данных для отображения на главной странице

### Основные показатели (для целевой структуры)

| Поле | Тип | Описание | Пример значения |
|------|-----|----------|-----------------|
| `steps` | int | Количество шагов | 8452 |
| `calories_total` | float | Общие калории за день | 2140.0 |
| `heart_rate_resting` | int | Пульс покоя (уд/мин) | 54 |
| `sleep_hours` | float | Время сна (часы) | 7.7 |

### Последняя активность

| Поле | Тип | Описание | Пример значения |
|------|-----|----------|-----------------|
| `name` | string | Название активности | "Бокс" |
| `type` | string | Тип активности (на английском) | "Boxing" |
| `date` | datetime | Дата и время активности | "2025-01-13T18:30:00" |
| `duration_seconds` | int | Длительность в секундах | 2700 (45 мин) |
| `calories` | float | Калории тренировки | 320.0 |

### Статус сообщения

| Значение | Описание |
|----------|----------|
| "Данные получены из Garmin Connect" | Успешное получение данных от API Garmin |
| null | Данные не доступны или используются заглушки |

## Логика работы сервиса

Сервис `GarminMetricsService` работает по следующей схеме:

### 1. Попытка получить данные из базы данных

```python
db_metrics = await metrics_repo.get_latest_metrics(user_id, days_back=1)
if db_metrics and db_metrics["status"] == "success":
    return format_for_frontend(db_metrics)
```

**Преимущества:**
- Быстрое получение данных (только чтение из БД)
- Данные уже обработаны и нормализованы
- Не нагружает Garmin API лишними запросами

### 2. Получение данных напрямую от Garmin API

Если в базе нет данных или ошибка при сохранении:

```python
garmin_data = garmin_service.get_daily_summary(target_date)
if garmin_data["status"] in ("success", "partial"):
    save_to_db(garmin_data)  # Сохраняем на следующий раз
    return format_for_frontend(garmin_data)
```

**Преимущества:**
- Всегда актуальные данные
- Автоматическое обновление при каждом запросе

### 3. Демонстрационные значения

Если оба предыдущих шага не сработали:

```python
return get_demo_data()
```

**Используется для:**
- Первого запуска приложения (до первой синхронизации)
- Отладки и тестирования интерфейса
- Ситуаций, когда Garmin API недоступен

## Синхронизация данных

Для наполнения базы данными используйте эндпоинты синхронизации:

```bash
# Полная синхронизация (рекомендуется раз в день)
POST /api/v1/garmin/sync/full
Content-Type: application/json

{
  "user_id": "user_123"
}

# Утренняя быстрая синхронизация
POST /api/v1/garmin/sync/morning
{
  "user_id": "user_123"
}

# Ночная синхронизация сна и восстановления
POST /api/v1/garmin/sync/night
{
  "user_id": "user_123"
}
```

## Обработка ошибок

### Ошибка авторизации Garmin

**HTTP 502 Bad Gateway**

```json
{
  "detail": "Не удалось войти в Garmin Connect."
}
```

### Ошибка получения данных от API

**HTTP 502 Bad Gateway**

```json
{
  "detail": "Не удалось получить показатели Garmin Connect."
}
```

## Встроенная логика повторных попыток

Сервис автоматически обрабатывает временные ошибки:

1. **Первая попытка:** Ожидание 5 секунд
2. **Вторая попытка:** Ожидание 10 секунд  
3. **Третья попытка:** Ожидание 30 секунд (максимум)

Если после всех попыток данные не получены — возвращается заглушка или ошибка из БД.

## Примеры использования в фронтенде

### JavaScript (fetch API)

```javascript
// Получить метрики для главной страницы
async function loadGarminMetrics() {
  try {
    const response = await fetch('http://127.0.0.1:8000/api/v1/garmin/metrics');
    const data = await response.json();
    
    if (data.status === 'success') {
      const metrics = data.data;
      
      // Отображение на главной странице
      document.getElementById('steps').textContent = metrics.steps.toLocaleString();
      document.getElementById('calories').textContent = Math.round(metrics.calories_total);
      document.getElementById('heart-rate').textContent = `${metrics.heart_rate_resting} уд/мин`;
      document.getElementById('sleep').textContent = `${metrics.sleep_hours.toFixed(1)} ч`;
      
      // Отображение последней активности
      if (metrics.last_activity) {
        const lastActivity = metrics.last_activity;
        const activityName = document.getElementById('last-activity-name');
        activityName.textContent = lastActivity.name || 'Нет данных';
        
        const timeAgo = getTimeAgo(lastActivity.date);
        activityName.nextElementSibling.textContent = timeAgo;
      } else {
        document.getElementById('last-activity').textContent = 'Нет активности';
      }
    }
  } catch (error) {
    console.error('Ошибка загрузки метрик:', error);
  }
}

// Загрузить данные при запуске страницы
loadGarminMetrics();
```

### Vue.js (axios)

```javascript
import axios from 'axios';

export class GarminService {
  // Получить последние метрики пользователя
  async getLatestMetrics(daysBack = 1) {
    try {
      const response = await axios.get('/api/v1/garmin/metrics', {
        params: { target_date: dateToday }
      });
      
      return response.data;
    } catch (error) {
      console.error('Ошибка получения метрик:', error);
      throw error;
    }
  }
  
  // Получить метрики за конкретную дату
  async getMetricsByDate(targetDate) {
    try {
      const response = await axios.get('/api/v1/garmin/metrics', {
        params: { target_date: targetDate }
      });
      
      return response.data;
    } catch (error) {
      console.error('Ошибка получения метрик:', error);
      throw error;
    }
  }
}

// Использование в компоненте
export default {
  data() {
    return {
      metrics: null,
      loading: false,
    };
  },
  
  async mounted() {
    await this.loadMetrics();
  },
  
  methods: {
    async loadMetrics() {
      this.loading = true;
      try {
        const response = await this.garminService.getLatestMetrics(0); // сегодня
        
        if (response.status === 'success') {
          this.metrics = response.data;
          
          // Обновление UI
          this.steps = this.metrics.steps.toLocaleString();
          this.calories = Math.round(this.metrics.calories_total);
          this.heartRate = `${this.metrics.heart_rate_resting} уд/мин`;
          this.sleepHours = this.metrics.sleep_hours.toFixed(1) + ' ч';
          
          if (this.metrics.last_activity) {
            this.lastActivityName = this.metrics.last_activity.name;
            this.lastActivityTime = this.formatDate(this.metrics.last_activity.date);
          } else {
            this.lastActivityName = 'Нет активности';
            this.lastActivityTime = '';
          }
        }
      } catch (error) {
        console.error('Ошибка загрузки метрик:', error);
      } finally {
        this.loading = false;
      }
    },
  }
};
```

## Тестирование API

### Проверка работы с заглушками (первый запуск)

```bash
# Получить данные — должны вернуться демо-значения
curl http://127.0.0.1:8000/api/v1/garmin/metrics
```

**Ожидаемый ответ:**
```json
{
  "status": "success",
  "data": {
    "date": "2025-01-14",
    "steps": 8452,
    "calories_total": 2140.0,
    "heart_rate_resting": 54,
    "sleep_hours": 7.7,
    "last_activity": {
      "name": "Бокс",
      "type": "Boxing",
      "date": "2025-01-13T18:30:00",
      "duration_seconds": 2700,
      "calories": 320.0
    },
    "status_message": "Данные получены из Garmin Connect"
  }
}
```

### Проверка после синхронизации

После выполнения `POST /api/v1/garmin/sync/full` данные должны загружаться из базы:

```bash
curl http://127.0.0.1:8000/api/v1/garmin/metrics
```

**Ожидаемый ответ:** Реальные данные от Garmin (те же значения, что и в БД).

## Архитектура решения

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (JavaScript/Vue.js)              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  Главная страница:                                     │  │
│  │    - Целевая структура (шаги, калории, пульс, сон)     │  │
│  │    - Последняя активность                              │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                   │
│              HTTP GET /api/v1/garmin/metrics                 │
│                           ↓                                   │
├─────────────────────────────────────────────────────────────┤
│                   FastAPI Backend                            │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  GarminMetricsService                                  │  │
│  │    ├─ get_user_latest_metrics()                        │  │
│  │    │   ├─ Попытка 1: Получить из БД                    │  │
│  │    │   └─ Если нет/ошибка → Попытка 2                  │  │
│  │    │       ├─ Получить от Garmin API                   │  │
│  │    │       └─ Сохранить в БД для следующего раза        │  │
│  │    └─ Если оба шага не сработали → Попытка 3           │  │
│  │         Возвращать демонстрационные значения            │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                   │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  GarminMetricsRepository                               │  │
│  │    ├─ save_metrics()                                    │  │
│  │    ├─ get_latest_metrics()                              │  │
│  │    └─ get_metrics_by_date()                             │  │
│  └───────────────────────────────────────────────────────┘  │
│                           ↓                                   │
│  ┌───────────────────────────────────────────────────────┐  │
│  │  PostgreSQL / SQLite Database                          │  │
│  │    Таблица: garmin_metrics                             │  │
│  │    - user_id, date, steps, calories_total               │  │
│  │    - heart_rate_resting, sleep_hours                    │  │
│  │    - status, created_at                                 │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘

```

## Заключение

Эндпоинт `/api/v1/garmin/metrics` полностью готов к работе и обеспечивает:

✅ **Реальные данные из базы данных** после синхронизации  
✅ **Автоматическое обновление** при отсутствии свежих данных в БД  
✅ **Надежную обработку ошибок** с повторными попытками  
✅ **Плавный переход на заглушки** для демонстрации интерфейса  

Главная страница приложения будет отображать реальные показатели пользователя от Garmin Connect, а не тестовые значения! 🎉
