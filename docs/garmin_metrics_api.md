# API Метрик Garmin Connect

## Эндпоинт: `GET /api/v1/garmin/metrics`

Этот эндпоинт возвращает данные для отображения на главной странице приложения.

### Параметры запроса

| Параметр | Тип | Обязательный | Описание |
|----------|-----|--------------|----------|
| `target_date` | date (YYYY-MM-DD) | Нет | Дата для получения метрик. Если не указан — берётся сегодня |

### Пример вызова

```bash
# Получить данные за сегодня
curl http://127.0.0.1:8000/api/v1/garmin/metrics

# Получить данные за конкретную дату
curl "http://127.0.0.1:8000/api/v1/garmin/metrics?target_date=2025-01-14"
```

### Пример ответа (успешный)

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

### Структура данных для отображения на главной странице

| Поле | Тип | Описание | Пример значения |
|------|-----|----------|-----------------|
| `date` | string (YYYY-MM-DD) | Дата метрик | `"2025-01-14"` |
| `steps` | integer | Количество шагов | `8452` |
| `calories_total` | float | Общие калории за день | `2140.0` |
| `heart_rate_resting` | integer | Пульс покоя (уд/мин) | `54` |
| `sleep_hours` | float | Время сна в часах | `7.7` |
| `last_activity` | object | Последняя активность | см. ниже |

#### Структура `last_activity`:

| Поле | Тип | Описание | Пример значения |
|------|-----|----------|-----------------|
| `activity_id` | string \| null | ID активности | `"act_12345"` или `null` |
| `name` | string \| null | Название активности | `"Бокс"` |
| `type` | string \| null | Тип активности | `"Boxing"` |
| `date` | string (ISO 8601) | Дата и время активности | `"2025-01-13T18:30:00"` |
| `duration_seconds` | integer \| null | Длительность в секундах | `2700` или `null` |
| `calories` | float \| null | Калории тренировки | `320.0` или `null` |

### Стратегия получения данных

API использует следующую иерархию источников:

1. **База данных** — если синхронизация прошла успешно, данные берутся из таблицы `garmin_metrics`
2. **Garmin API напрямую** — если в БД нет данных или ошибка, запрашиваются напрямую у Garmin Connect
3. **Заглушки (demo data)** — если оба предыдущих шага не сработали

### Обработка ошибок

| Код статуса | Описание | Пример ответа |
|-------------|----------|---------------|
| `200 OK` | Успешный ответ | См. выше |
| `401 Unauthorized` | Не авторизован (если требуется аутентификация) | ```json {"detail": "Необходима авторизация"}``` |
| `502 Bad Gateway` | Ошибка при получении данных от Garmin | ```json {"detail": "Не удалось получить показатели Garmin Connect."}``` |

### Примеры использования в JavaScript (фронтенд)

#### Fetch API:

```javascript
// Получить данные за сегодня
async function getGarminMetrics() {
  const response = await fetch('http://127.0.0.1:8000/api/v1/garmin/metrics');
  
  if (!response.ok) {
    throw new Error(`HTTP error! status: ${response.status}`);
  }
  
  const data = await response.json();
  return data.data; // возвращаем только поле data для удобства
}

// Использование в HTML
getGarminMetrics().then(metrics => {
  console.log('Шаги:', metrics.steps);           // 8452
  console.log('Калории:', metrics.calories_total); // 2140.0
  console.log('Пульс покоя:', metrics.heart_rate_resting); // 54
  console.log('Сон:', metrics.sleep_hours, 'часов'); // 7.7
  
  if (metrics.last_activity) {
    console.log('Последняя активность:', metrics.last_activity.name); // "Бокс"
  }
});
```

#### Axios:

```javascript
import axios from 'axios';

async function getGarminMetrics() {
  const response = await axios.get('/api/v1/garmin/metrics');
  return response.data.data;
}
```

### Примечания

- Данные автоматически обновляются после успешной синхронизации (через планировщик или ручную синхронизацию)
- Если пользователь ещё не авторизован в Garmin Connect, будут возвращены заглушки для демонстрации интерфейса
- Для получения реальных данных необходимо выполнить авторизацию через `/api/v1/garmin/auth` и затем синхронизацию
