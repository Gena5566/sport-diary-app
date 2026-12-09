"""
Тестирование AI Coach модели через curl/PowerShell
Запустите после перезапуска сервера FastAPI
"""

$baseUrl = "http://localhost:8000"

Write-Host "=" * 70 -NoNewline
Write-Host "`nПРОВЕРКА РАБОТЫ AI COACH МОДЕЛИ`n" -ForegroundColor Cyan
Write-Host "=" * 70 -NoNewline

# 1. Проверка доступности API
Write-Host "`n[1] Проверка корневых эндпоинтов..."
try {
    $response = Invoke-RestMethod -Uri "$baseUrl/api" -Method Get
    Write-Host "   ✓ API доступен: $($response.message)"
} catch {
    Write-Host "   ✗ Ошибка: $_" -ForegroundColor Red
}

# 2. Проверка Garmin metrics endpoint
Write-Host "`n[2] Проверка Garmin metrics..."
try {
    $response = Invoke-RestMethod -Uri "$baseUrl/api/garmin/metrics" -Method Get
    Write-Host "   ✓ Garmin API работает"
    Write-Host "   Статус: $($response.status)"
    Write-Host "   Источник: $($response.source)"
} catch {
    Write-Host "   ✗ Ошибка Garmin API: $_" -ForegroundColor Yellow
}

# 3. Проверка AI Coach analyze endpoint (требует owner_id)
Write-Host "`n[3] Проверка AI Coach analysis..."
try {
    $response = Invoke-RestMethod `
        -Uri "$baseUrl/api/ai-coach/analyze?owner_id=1" `
        -Method Post `
        -ContentType "application/json"
    
    Write-Host "   ✓ AI Coach API работает!"
    Write-Host "   Анализ завершен: $($response.ai_conclusions.Substring(0, [Math]::Min(50, $response.ai_conclusions.Length)))..."
    Write-Host "   Оценка нагрузки: $($response.load_assessment)"
    
} catch {
    Write-Host "   ✗ Ошибка AI Coach API: $_" -ForegroundColor Yellow
    
    # Показываем детальную ошибку для отладки
    if ($_.Exception.Response.StatusCode.Value__ -eq 404) {
        Write-Host "   Подсказка: endpoint /api/ai-coach/analyze не найден. Проверьте main.py" -ForegroundColor Yellow
    } elseif ($_.Exception.Response.StatusCode.Value__ -eq 500) {
        Write-Host "   Ошибка сервера (возможно, нет данных в БД)" -ForegroundColor Yellow
    }
}

# 4. Создание тестового профиля атлета
Write-Host "`n[4] Создание тестового профиля атлета..."
try {
    $profileData = @{
        age_group = "25-30"
        height_cm = 178.0
        weight_kg = 75.0
        sports_experience = @{
            "boxing" = @{years = 5; level = "intermediate"}
            "mma" = @{years = 2; level = "beginner"}
        }
        training_goals = @{
            "strength" = "Увеличить силовые показатели"
            "endurance" = "Повысить выносливость к бою"
            "recovery" = "Оптимизировать восстановление"
        }
    } | ConvertTo-Json
    
    $response = Invoke-RestMethod `
        -Uri "$baseUrl/api/ai-coach/profile?owner_id=1" `
        -Method Post `
        -ContentType "application/json" `
        -Body $profileData
    
    Write-Host "   ✓ Профиль создан!"
    Write-Host "   ID: $($response.id)"
    Write-Host "   Возраст: $($response.age_group)"
    
} catch {
    Write-Host "   ✗ Ошибка создания профиля: $_" -ForegroundColor Yellow
}

# 5. Добавление наблюдения в память AI
Write-Host "`n[5] Добавление наблюдения в долговременную память..."
try {
    $observation = @{
        observation_text = "После спаррингов чувствую усталость в ногах, восстановление занимает больше времени"
        source_type = "chat"
    } | ConvertTo-Json
    
    Invoke-RestMethod `
        -Uri "$baseUrl/api/ai-coach/observations?owner_id=1" `
        -Method Post `
        -ContentType "application/json" `
        -Body $observation
    
    Write-Host "   ✓ Наблюдение добавлено!"
    
} catch {
    Write-Host "   ✗ Ошибка: $_" -ForegroundColor Yellow
}

Write-Host "`n" + "=" * 70 -NoNewline
Write-Host "`nТЕСТИРОВАНИЕ ЗАВЕРШЕНО`n" -ForegroundColor Cyan
Write-Host "=" * 70 -NoNewline
