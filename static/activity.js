async function checkAuthForActivity() {
    window.AppTimeZone = 'Europe/Kyiv';
    try {
        const response = await fetch('/api/v1/auth/me', {
            credentials: 'same-origin',
        });
        if (response.ok) {
            const user = await response.json();
            window.AppTimeZone = user.timezone || 'Europe/Kyiv';
            window.AppI18n?.setLanguage(user.preferred_language || 'en');
        }
    } catch (_) {}
}

let currentActivity = null;

function getActivityTimezone() {
    return window.AppTimeZone || 'Europe/Kyiv';
}

function setText(id, value, fallback = 'Нет данных') {
    const element = document.getElementById(id);
    if (element) {
        element.textContent =
            value === null || value === undefined || value === ''
                ? fallback
                : value;
    }
}

function formatNumber(value, digits = 1) {
    if (value === null || value === undefined || value === '') {
        return null;
    }

    const number = Number(value);
    if (!Number.isFinite(number)) return null;

    return new Intl.NumberFormat(window.AppI18n?.locale() || 'ru-RU', {
        maximumFractionDigits: digits,
    }).format(number);
}

function formatDuration(seconds) {
    if (seconds === null || seconds === undefined) return null;

    const total = Math.floor(Number(seconds));
    if (!Number.isFinite(total) || total < 0) return null;

    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    const remainingSeconds = total % 60;

    if (hours > 0) {
        return `${hours} ч ${minutes} мин ${remainingSeconds} сек`;
    }

    if (minutes > 0) {
        return `${minutes} мин ${remainingSeconds} сек`;
    }

    return `${remainingSeconds} сек`;
}

function formatDistance(meters) {
    if (meters === null || meters === undefined) return null;

    const value = Number(meters);
    if (!Number.isFinite(value) || value < 0) return null;

    if (value >= 1000) {
        return `${formatNumber(value / 1000, 2)} км`;
    }

    return `${formatNumber(value, 0)} м`;
}

function formatSpeed(metersPerSecond) {
    if (metersPerSecond === null || metersPerSecond === undefined) {
        return null;
    }

    const value = Number(metersPerSecond);
    if (!Number.isFinite(value) || value < 0) return null;

    return `${formatNumber(value * 3.6, 2)} км/ч`;
}

function formatPace(secondsPerKm) {
    if (secondsPerKm === null || secondsPerKm === undefined) {
        return null;
    }

    const value = Number(secondsPerKm);
    if (!Number.isFinite(value) || value <= 0) return null;

    const total = Math.round(value);
    const minutes = Math.floor(total / 60);
    const seconds = total % 60;

    return `${minutes}:${String(seconds).padStart(2, '0')} мин/км`;
}

function formatDateTime(value) {
    if (!value) return null;

    const raw = String(value);
    const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw);
    const normalized = hasTimezone ? raw : `${raw}Z`;
    const date = new Date(normalized);

    if (Number.isNaN(date.getTime())) return null;

    return new Intl.DateTimeFormat(window.AppI18n?.locale() || 'ru-RU', {
        timeZone: getActivityTimezone(),
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23',
    }).format(date);
}

function formatDateTimeLocal(value) {
    if (!value) return '';
    const raw = String(value);
    const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw)
        ? raw
        : `${raw}Z`;
    const date = new Date(normalized);
    if (Number.isNaN(date.getTime())) return '';

    const parts = new Intl.DateTimeFormat('en-CA', {
        timeZone: getActivityTimezone(),
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23',
    }).formatToParts(date);
    const values = Object.fromEntries(
        parts.map(part => [part.type, part.value])
    );
    return `${values.year}-${values.month}-${values.day}T${values.hour}:${values.minute}`;
}

function localDateTimeToIso(value) {
    if (!value) return null;
    const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
    if (!match) throw new Error('Проверьте формат даты и времени.');

    const [, year, month, day, hour, minute] = match.map(Number);
    const desiredUtc = Date.UTC(year, month - 1, day, hour, minute);
    let utcTimestamp = desiredUtc;

    for (let attempt = 0; attempt < 2; attempt++) {
        const parts = new Intl.DateTimeFormat('en-CA', {
            timeZone: getActivityTimezone(),
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit',
            hourCycle: 'h23',
        }).formatToParts(new Date(utcTimestamp));
        const values = Object.fromEntries(
            parts.map(part => [part.type, Number(part.value)])
        );
        const representedUtc = Date.UTC(
            values.year,
            values.month - 1,
            values.day,
            values.hour,
            values.minute
        );
        utcTimestamp = desiredUtc - (representedUtc - utcTimestamp);
    }

    return new Date(utcTimestamp).toISOString();
}

function showOptionalBlock(blockId, textId, value) {
    const block = document.getElementById(blockId);
    const text = document.getElementById(textId);

    if (value && block && text) {
        text.textContent = value;
        block.hidden = false;
    }
}


function setResourceSyncStatus(elementId, status, hasGarminActivity) {
    const element = document.getElementById(elementId);
    if (!element) return;

    const messages = {
        pending: 'Данные ожидают загрузки при следующей синхронизации Garmin.',
        failed: 'Не удалось получить данные. Повторите синхронизацию Garmin.',
    };
    const message = hasGarminActivity
        ? messages[status] || ''
        : '';
    element.textContent = message;
    element.hidden = !message;
}

function renderGarminDetails(details, hasGarminActivity) {
    const resourceStatus = details?.resource_status || {};

    const formatMetric = (value, suffix, digits = 1) => {
        const formatted = formatNumber(value, digits);
        return formatted === null ? null : `${formatted} ${suffix}`;
    };

    setResourceSyncStatus(
        'trainingEffectSyncStatus',
        resourceStatus.summary?.status || 'pending',
        hasGarminActivity
    );
    setResourceSyncStatus(
        'heartRateZonesSyncStatus',
        resourceStatus.hr_zones?.status || 'pending',
        hasGarminActivity
    );

    setText(
        'aerobicEffectValue',
        formatNumber(details?.aerobic_training_effect, 1)
    );

    setText(
        'anaerobicEffectValue',
        formatNumber(details?.anaerobic_training_effect, 1)
    );

    setText('trainingBenefitValue', details?.training_benefit);

    setText(
        'minElevationValue',
        formatMetric(details?.min_elevation_meters, 'м')
    );
    setText(
        'maxElevationValue',
        formatMetric(details?.max_elevation_meters, 'м')
    );
    setText(
        'avgElevationValue',
        formatMetric(details?.avg_elevation_meters, 'м')
    );

    setText(
        'minTemperatureValue',
        formatMetric(details?.min_temperature_celsius, '°C')
    );
    setText(
        'maxTemperatureValue',
        formatMetric(details?.max_temperature_celsius, '°C')
    );
    setText(
        'avgTemperatureValue',
        formatMetric(details?.avg_temperature_celsius, '°C')
    );

    const container = document.getElementById('heartRateZones');
    if (!container) return;

    const zones = Array.isArray(details?.hr_zones)
        ? [...details.hr_zones].sort(
            (a, b) => Number(a.zone_number) - Number(b.zone_number)
        )
        : [];

    if (zones.length === 0) {
        container.innerHTML =
            '<p class="activity-zones-empty">Нет данных о зонах ЧСС</p>';
        return;
    }

    container.replaceChildren();

    zones.forEach((zone) => {
        const number = Number(zone.zone_number);
        const seconds = Number(zone.seconds);
        const percentage = zone.percentage === null
            || zone.percentage === undefined
            || zone.percentage === ''
            ? null
            : Number(zone.percentage);

        if (
            !Number.isInteger(number) ||
            !Number.isFinite(seconds) ||
            seconds < 0
        ) {
            return;
        }

        const safePercentage = percentage !== null
            && Number.isFinite(percentage)
            ? Math.max(0, Math.min(100, percentage))
            : null;
        const barPercentage = safePercentage ?? 0;
        const percentageLabel = safePercentage === null
            ? '—'
            : `${formatNumber(safePercentage, 1)}%`;

        const item = document.createElement('div');
        item.className = 'activity-zone';

        const header = document.createElement('div');
        header.className = 'activity-zone-header';

        const title = document.createElement('strong');
        title.textContent = `Зона ${number}`;

        const time = document.createElement('span');
        time.textContent =
            `${formatDuration(seconds) || 'Нет данных'} · ` +
            percentageLabel;

        header.append(title, time);

        const track = document.createElement('div');
        track.className = 'activity-zone-track';
        track.setAttribute('role', 'img');
        track.setAttribute(
            'aria-label',
            safePercentage === null
                ? `Зона ${number}: процент неизвестен`
                : `Зона ${number}: ${formatNumber(safePercentage, 1)} процентов`
        );

        const bar = document.createElement('div');
        bar.className = 'activity-zone-bar';
        bar.style.width = `${barPercentage}%`;

        track.appendChild(bar);

        const boundary = document.createElement('p');
        boundary.className = 'activity-zone-boundary';

        const lowerBoundary = zone.low_boundary == null
            ? null
            : Number(zone.low_boundary);
        boundary.textContent = Number.isFinite(lowerBoundary)
            ? `Нижняя граница: ${formatNumber(lowerBoundary, 0)} уд/мин`
            : '';

        item.append(header, track);

        if (boundary.textContent) {
            item.appendChild(boundary);
        }

        container.appendChild(item);
    });

    if (!container.children.length) {
        container.innerHTML =
            '<p class="activity-zones-empty">Нет корректных данных о зонах ЧСС</p>';
    }
}

function appendDetailRow(container, label, value) {
    const row = document.createElement('p');
    const name = document.createElement('span');
    const content = document.createElement('strong');
    name.textContent = label;
    content.textContent = value == null || value === '' ? '—' : String(value);
    row.append(name, content);
    container.appendChild(row);
}

function renderStrengthDetails(activity) {
    const section = document.getElementById('activityStrengthSection');
    const summaryContainer = document.getElementById('strengthSummary');
    const garminSetsContainer = document.getElementById('garminStrengthSets');
    const segmentsContainer = document.getElementById('activitySegments');
    if (!section || !summaryContainer || !garminSetsContainer || !segmentsContainer) {
        return;
    }

    summaryContainer.replaceChildren();
    garminSetsContainer.replaceChildren();
    segmentsContainer.replaceChildren();

    const summary = activity.strength_summary;
    const garminSets = Array.isArray(activity.garmin_sets)
        ? activity.garmin_sets
        : [];
    const segments = Array.isArray(activity.segments)
        ? activity.segments
        : [];
    const isStrengthActivity = /strength|weight.?training|weightlifting/i.test(
        activity.training_type || ''
    );
    const exerciseSetsStatus = activity.garmin_details
        ?.resource_status?.exercise_sets?.status || 'pending';
    setResourceSyncStatus(
        'strengthSyncStatus',
        exerciseSetsStatus,
        Boolean(activity.activity_id)
    );
    const hasSummary = summary && (
        summary.total_exercises
        || summary.total_sets
        || summary.total_rest_periods
        || summary.total_records
        || (isStrengthActivity && exerciseSetsStatus === 'success')
    );

    if (hasSummary) {
        const summaryCard = document.createElement('div');
        summaryCard.className = 'activity-details';
        appendDetailRow(summaryCard, 'Источник силовых данных', summary.source);
        appendDetailRow(summaryCard, 'Упражнения', summary.total_exercises);
        appendDetailRow(summaryCard, 'Общее число подходов', summary.total_sets);
        appendDetailRow(summaryCard, 'Периоды отдыха', summary.total_rest_periods);
        appendDetailRow(summaryCard, 'Общее число повторений', summary.total_repetitions);
        appendDetailRow(
            summaryCard,
            'Время выполнения подходов',
            formatDuration(summary.work_time_seconds)
        );
        appendDetailRow(
            summaryCard,
            'Общее время отдыха',
            formatDuration(summary.rest_time_seconds)
        );
        appendDetailRow(
            summaryCard,
            'Среднее время подхода',
            formatDuration(summary.average_set_duration_seconds)
        );
        summaryContainer.appendChild(summaryCard);
    }

    if (
        isStrengthActivity
        && activity.activity_id
        && exerciseSetsStatus === 'success'
        && garminSets.length === 0
    ) {
        const status = document.getElementById('strengthSyncStatus');
        if (status) {
            status.textContent =
                'Garmin Connect не предоставил данные подходов для этой тренировки.';
            status.hidden = false;
        }
    }

    if (garminSets.length) {
        const list = document.createElement('div');
        list.className = 'activity-strength-list';
        garminSets.forEach((set, index) => {
            const card = document.createElement('article');
            card.className = 'activity-strength-item';
            const heading = document.createElement('h4');
            const setName = set.exercise_name || 'Запись Garmin';
            heading.textContent = `${index + 1}. ${setName}`;
            card.appendChild(heading);
            const details = document.createElement('div');
            details.className = 'activity-details';
            appendDetailRow(details, 'Тип записи', set.set_type);
            appendDetailRow(details, 'Повторения', set.repetition_count);
            appendDetailRow(
                details,
                'Вес',
                set.weight == null
                    ? null
                    : `${formatNumber(set.weight, 2)} ${set.weight_unit || ''}`.trim()
            );
            appendDetailRow(details, 'Длительность', formatDuration(set.duration_seconds));
            appendDetailRow(details, 'Категория', set.exercise_category);
            card.appendChild(details);
            list.appendChild(card);
        });
        garminSetsContainer.appendChild(list);
    }

    if (segments.length) {
        segments.forEach((segment, segmentIndex) => {
            const card = document.createElement('article');
            card.className = 'activity-segment-card';
            const heading = document.createElement('h3');
            heading.textContent =
                segment.name || `Сегмент ${segment.order_index ?? segmentIndex + 1}`;
            card.appendChild(heading);
            const metadata = document.createElement('p');
            metadata.className = 'activity-segment-meta';
            const type = segment.segment_type || 'other';
            const duration = formatDuration(segment.duration_seconds);
            metadata.textContent = [type, duration].filter(Boolean).join(' · ');
            card.appendChild(metadata);

            (Array.isArray(segment.groups) ? segment.groups : []).forEach(group => {
                const groupRow = document.createElement('p');
                groupRow.className = 'activity-segment-group';
                groupRow.textContent = [
                    group.name || group.group_type || 'Группа упражнений',
                    group.rounds_count ? `${group.rounds_count} кругов` : null,
                    group.rest_seconds != null
                        ? `Отдых ${formatDuration(group.rest_seconds)}`
                        : null,
                ].filter(Boolean).join(' · ');
                card.appendChild(groupRow);
            });

            (Array.isArray(segment.exercises) ? segment.exercises : []).forEach(exercise => {
                const exerciseCard = document.createElement('div');
                exerciseCard.className = 'activity-segment-exercise';
                const exerciseHeading = document.createElement('h4');
                exerciseHeading.textContent = exercise.exercise_name || 'Упражнение';
                exerciseCard.appendChild(exerciseHeading);

                const sets = Array.isArray(exercise.sets) ? exercise.sets : [];
                if (sets.length) {
                    const setList = document.createElement('ul');
                    sets.forEach(set => {
                        const item = document.createElement('li');
                        const fields = [
                            set.set_number ? `Подход ${set.set_number}` : null,
                            set.repetitions != null ? `${set.repetitions} повт.` : null,
                            set.weight_kg != null
                                ? `${formatNumber(set.weight_kg, 2)} кг`
                                : null,
                            formatDuration(set.duration_seconds),
                            set.rest_seconds != null
                                ? `отдых ${formatDuration(set.rest_seconds)}`
                                : null,
                        ].filter(Boolean);
                        item.textContent = fields.join(' · ') || 'Данные подхода отсутствуют';
                        setList.appendChild(item);
                    });
                    exerciseCard.appendChild(setList);
                }
                card.appendChild(exerciseCard);
            });

            segmentsContainer.appendChild(card);
        });
    }

    const hasStrengthData = isStrengthActivity
        || hasSummary
        || garminSets.length > 0
        || segments.length > 0;
    section.hidden = !hasStrengthData;
}

function renderActivity(activity) {
    currentActivity = activity;
    renderGarminDetails(activity.garmin_details, Boolean(activity.activity_id));
    renderStrengthDetails(activity);
    setText('activityTitle', activity.title || 'Активность Garmin');
    setText('activityType', activity.training_type);
    setText('activityDate', formatDateTime(activity.started_at));

    setText('durationValue', formatDuration(activity.duration_seconds));
    setText('distanceValue', formatDistance(activity.distance_meters));
    setText('caloriesValue', formatNumber(activity.calories, 0)
        ? `${formatNumber(activity.calories, 0)} ккал`
        : null);
    setText('paceValue', formatPace(activity.avg_pace_seconds_per_km));

    setText('avgHeartRateValue', activity.avg_heart_rate != null
        ? `${formatNumber(activity.avg_heart_rate, 0)} уд/мин`
        : null);
    setText('maxHeartRateValue', activity.max_heart_rate != null
        ? `${formatNumber(activity.max_heart_rate, 0)} уд/мин`
        : null);

    setText('avgSpeedValue', formatSpeed(activity.avg_speed));
    setText('maxSpeedValue', formatSpeed(activity.max_speed));

    setText('elevationGainValue', activity.elevation_gain_meters != null
        ? `${formatNumber(activity.elevation_gain_meters, 0)} м`
        : null);
    setText('elevationLossValue', activity.elevation_loss_meters != null
        ? `${formatNumber(activity.elevation_loss_meters, 0)} м`
        : null);

    setText('statusValue', activity.status);
    setText('intensityValue', activity.intensity);
    setText('exertionValue', activity.perceived_exertion);
    setText('endedAtValue', formatDateTime(activity.ended_at));
    setText('activityIdValue', activity.activity_id);
    setText('createdAtValue', formatDateTime(activity.created_at));
    setText('updatedAtValue', formatDateTime(activity.updated_at));

    showOptionalBlock(
        'activityDescriptionBlock',
        'activityDescription',
        activity.description
    );
    showOptionalBlock(
        'activityNotesBlock',
        'activityNotes',
        activity.notes
    );

    document.getElementById('activityLoading').hidden = true;
    document.getElementById('activityContent').hidden = false;
    const editSection = document.getElementById('activityEditSection');
    if (editSection) editSection.hidden = activity.id == null;
}

function fillActivityEditForm(activity) {
    const durationSeconds = Number(activity.duration_seconds);
    const validDuration = Number.isFinite(durationSeconds) && durationSeconds >= 0
        ? Math.floor(durationSeconds)
        : null;
    const values = {
        editActivityTitle: activity.title,
        editActivityType: activity.training_type,
        editActivityStatus: activity.status,
        editActivityStartedAt: formatDateTimeLocal(activity.started_at),
        editActivityEndedAt: formatDateTimeLocal(activity.ended_at),
        editActivityDurationHours: validDuration === null
            ? ''
            : Math.floor(validDuration / 3600),
        editActivityDurationMinutes: validDuration === null
            ? ''
            : Math.floor((validDuration % 3600) / 60),
        editActivityDistance: activity.distance_meters,
        editActivityCalories: activity.calories,
        editActivityAvgHeartRate: activity.avg_heart_rate,
        editActivityMaxHeartRate: activity.max_heart_rate,
        editActivityAvgSpeed: activity.avg_speed,
        editActivityMaxSpeed: activity.max_speed,
        editActivityPace: activity.avg_pace_seconds_per_km,
        editActivityElevationGain: activity.elevation_gain_meters,
        editActivityElevationLoss: activity.elevation_loss_meters,
        editActivityIntensity: activity.intensity,
        editActivityExertion: activity.perceived_exertion,
        editActivityDescription: activity.description,
        editActivityNotes: activity.notes,
    };

    for (const [id, value] of Object.entries(values)) {
        const input = document.getElementById(id);
        if (input) input.value = value ?? '';
    }
}

function getActivityEditPayload() {
    const read = id => document.getElementById(id)?.value ?? '';
    const numberOrNull = (id, integer = false) => {
        const value = read(id).trim();
        if (!value) return null;
        const number = Number(value);
        if (!Number.isFinite(number) || number < 0) {
            throw new Error('Числовые показатели должны быть неотрицательными.');
        }
        return integer ? Math.round(number) : number;
    };
    const durationHours = numberOrNull('editActivityDurationHours', true);
    const durationMinutes = numberOrNull('editActivityDurationMinutes', true);
    if (durationMinutes !== null && durationMinutes > 59) {
        throw new Error('Минуты должны быть в диапазоне от 0 до 59.');
    }
    const durationSeconds = durationHours === null && durationMinutes === null
        ? null
        : (durationHours || 0) * 3600 + (durationMinutes || 0) * 60;

    return {
        title: read('editActivityTitle').trim(),
        training_type: read('editActivityType').trim() || null,
        status: read('editActivityStatus'),
        started_at: localDateTimeToIso(read('editActivityStartedAt')),
        ended_at: localDateTimeToIso(read('editActivityEndedAt')),
        duration_seconds: durationSeconds,
        distance_meters: numberOrNull('editActivityDistance'),
        calories: numberOrNull('editActivityCalories'),
        avg_heart_rate: numberOrNull('editActivityAvgHeartRate'),
        max_heart_rate: numberOrNull('editActivityMaxHeartRate'),
        avg_speed: numberOrNull('editActivityAvgSpeed'),
        max_speed: numberOrNull('editActivityMaxSpeed'),
        avg_pace_seconds_per_km: numberOrNull('editActivityPace'),
        elevation_gain_meters: numberOrNull('editActivityElevationGain'),
        elevation_loss_meters: numberOrNull('editActivityElevationLoss'),
        intensity: read('editActivityIntensity').trim() || null,
        perceived_exertion: numberOrNull('editActivityExertion'),
        description: read('editActivityDescription').trim() || null,
        notes: read('editActivityNotes').trim() || null,
    };
}

function initActivityEditor() {
    const section = document.getElementById('activityEditSection');
    const button = document.getElementById('editActivityButton');
    const form = document.getElementById('activityEditForm');
    const message = document.getElementById('activityEditMessage');
    const cancelButton = document.getElementById('cancelActivityEditButton');
    if (!section || !button || !form) return;

    button.addEventListener('click', () => {
        if (!currentActivity) return;
        fillActivityEditForm(currentActivity);
        if (message) {
            message.textContent = '';
            message.classList.remove('error');
        }
        form.hidden = false;
        button.hidden = true;
    });

    cancelButton?.addEventListener('click', () => {
        form.hidden = true;
        button.hidden = false;
        if (message) {
            message.textContent = '';
            message.classList.remove('error');
        }
    });

    form.addEventListener('submit', async event => {
        event.preventDefault();
        if (!currentActivity?.id) return;

        const saveButton = document.getElementById('saveActivityButton');
        if (saveButton) saveButton.disabled = true;
        if (message) {
            message.textContent = 'Сохранение изменений...';
            message.classList.remove('error');
        }

        try {
            const response = await fetch(
                `/api/v1/workouts/${encodeURIComponent(currentActivity.id)}`,
                {
                    method: 'PATCH',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': getActivityCsrfToken(),
                    },
                    body: JSON.stringify(getActivityEditPayload()),
                }
            );
            let result = {};
            try {
                result = await response.json();
            } catch (_) {
                result = {};
            }
            if (!response.ok) {
                throw new Error(
                    response.status === 401
                        ? 'Сессия истекла. Войдите снова и повторите сохранение.'
                        : result.detail || 'Не удалось сохранить тренировку.'
                );
            }

            currentActivity = { ...currentActivity, ...result };
            renderActivity(currentActivity);
            form.hidden = true;
            button.hidden = false;
            if (message) {
                message.textContent = 'Изменения сохранены.';
                message.classList.remove('error');
            }
        } catch (error) {
            if (message) {
                message.textContent = error.message || 'Не удалось сохранить тренировку.';
                message.classList.add('error');
            }
        } finally {
            if (saveButton) saveButton.disabled = false;
        }
    });
}

function getActivityCsrfToken() {
    const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/);
    return match ? decodeURIComponent(match[1]) : '';
}

async function loadLatestActivity() {
    await checkAuthForActivity();
    const loading = document.getElementById('activityLoading');
    const error = document.getElementById('activityError');
    const workoutId = new URLSearchParams(window.location.search).get('workout_id');
    const pageTitle = document.getElementById('activityPageTitle');
    const pageDescription = document.getElementById('activityPageDescription');
    const endpoint = new URL('/api/v1/garmin/activity/latest', window.location.origin);

    if (workoutId !== null) {
        if (!/^[1-9]\d*$/.test(workoutId)) {
            loading.hidden = true;
            error.textContent = 'Некорректный идентификатор тренировки.';
            error.hidden = false;
            return;
        }

        endpoint.searchParams.set('workout_id', workoutId);
        if (pageTitle) pageTitle.textContent = 'Подробная информация о тренировке';
        if (pageDescription) {
            pageDescription.textContent = 'Данные тренировки из Дневника активности';
        }
    }

    try {
        const response = await fetch(endpoint.toString(), {
            credentials: 'same-origin',
        });

        if (!response.ok) {
            throw new Error('Не удалось получить данные активности.');
        }

        const result = await response.json();

        if (!result.activity) {
            loading.hidden = true;
            error.textContent = workoutId === null
                ? 'Сохранённые активности Garmin не найдены.'
                : 'Тренировка не найдена или недоступна.';
            error.hidden = false;
            return;
        }

        renderActivity(result.activity);
    } catch (exception) {
        loading.hidden = true;
        error.textContent = exception.message || 'Ошибка загрузки активности.';
        error.hidden = false;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    initActivityEditor();
    loadLatestActivity();
});
