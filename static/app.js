let currentUser = null;
let unauthorizedRecoveryPromise = null;
const API_BASE = '/api/v1/ai-coach';
const GARMIN_API_BASE = '/api/v1/garmin';
const WORKOUTS_API_BASE = '/api/v1/workouts';
const WELLBEING_API_BASE = '/api/v1/wellbeing';
const DEFAULT_TIMEZONE = 'Europe/Kyiv';

function getAccountTimezone() {
    return currentUser?.timezone || DEFAULT_TIMEZONE;
}

function datePartsInTimezone(date, timeZone = getAccountTimezone()) {
    const parts = new Intl.DateTimeFormat('en-CA', {
        timeZone,
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23',
    }).formatToParts(date);
    return Object.fromEntries(parts.map(part => [part.type, part.value]));
}

function dateInTimezone(date = new Date(), timeZone = getAccountTimezone()) {
    const parts = datePartsInTimezone(date, timeZone);
    return new Date(
        Number(parts.year),
        Number(parts.month) - 1,
        Number(parts.day)
    );
}

function localDateTimeToIso(value, timeZone = getAccountTimezone()) {
    if (!value) return null;
    const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
    if (!match) throw new Error('Проверьте формат даты и времени.');

    const [, year, month, day, hour, minute] = match.map(Number);
    const desiredUtc = Date.UTC(year, month - 1, day, hour, minute);
    let utcTimestamp = desiredUtc;

    for (let attempt = 0; attempt < 2; attempt++) {
        const parts = datePartsInTimezone(new Date(utcTimestamp), timeZone);
        const representedUtc = Date.UTC(
            Number(parts.year),
            Number(parts.month) - 1,
            Number(parts.day),
            Number(parts.hour),
            Number(parts.minute)
        );
        utcTimestamp = desiredUtc - (representedUtc - utcTimestamp);
    }

    const resolved = datePartsInTimezone(new Date(utcTimestamp), timeZone);
    if (
        Number(resolved.year) !== year
        || Number(resolved.month) !== month
        || Number(resolved.day) !== day
        || Number(resolved.hour) !== hour
        || Number(resolved.minute) !== minute
    ) {
        throw new Error('Выбранное местное время не существует в этом часовом поясе.');
    }

    return new Date(utcTimestamp).toISOString();
}

function dateKeyInTimezone(value, timeZone = getAccountTimezone()) {
    const raw = String(value);
    const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw)
        ? raw
        : `${raw}Z`;
    const date = new Date(normalized);
    if (Number.isNaN(date.getTime())) return null;
    const parts = datePartsInTimezone(date, timeZone);
    return `${parts.year}-${parts.month}-${parts.day}`;
}

function getCsrfToken() {
    if (typeof document === 'undefined' || !document.cookie) return '';
    const match = document.cookie.match(/(?:^|;\s*)csrf_token=([^;]*)/);
    return match ? decodeURIComponent(match[1]) : '';
}

function getInterfaceLocale() {
    return window.AppI18n?.locale() || 'ru-RU';
}

function applyPreferredLanguage(language) {
    if (window.AppI18n) {
        window.AppI18n.setLanguage(language, true);
    }
}

function syncNativeDateInputLanguage() {
    const language = document.documentElement.lang || 'en';
    document.querySelectorAll(
        'input[type="date"], input[type="datetime-local"], input[type="time"]'
    ).forEach(input => {
        input.lang = language;
    });
}

function showSettingsMessage(elementId, message, isError = false) {
    const element = document.getElementById(elementId);
    if (!element) return;
    element.textContent = message;
    element.classList.toggle('error', isError);
}

function isSecureCredentialTransport() {
    if (window.location.protocol === 'https:') return true;
    return ['localhost', '127.0.0.1', '[::1]', '::1'].includes(
        window.location.hostname
    );
}

async function readApiResponse(response) {
    let data = {};
    try {
        data = await response.json();
    } catch (_) {
        // Some error responses may not include a JSON body.
    }

    if (response.status === 401) {
        await handleUnauthorizedResponse();
    }

    if (!response.ok) {
        throw new Error(
            data.detail || 'Не удалось выполнить запрос. Попробуйте позже.'
        );
    }

    return data;
}

async function readJsonResponse(response) {
    if (typeof response.text !== 'function') {
        return response.json();
    }

    const body = await response.text();
    if (!body) return {};

    try {
        return JSON.parse(body);
    } catch {
        return { detail: body };
    }
}

async function handleUnauthorizedResponse() {
    if (!unauthorizedRecoveryPromise) {
        unauthorizedRecoveryPromise = Promise.resolve().then(() => {
            currentUser = null;
            window.AppTimeZone = DEFAULT_TIMEZONE;
            resetProfileSettingsForUnauthenticatedUser();
            const accountEmail = document.getElementById('accountEmail');
            if (accountEmail) accountEmail.textContent = '—';

            const authModal = document.getElementById('authModal');
            const loginError = document.getElementById('loginError');
            if (authModal) authModal.style.display = 'flex';
            if (loginError) {
                loginError.textContent = 'Сессия истекла. Войдите снова, чтобы продолжить.';
                loginError.style.display = 'block';
            }
        }).finally(() => {
            unauthorizedRecoveryPromise = null;
        });
    }

    await unauthorizedRecoveryPromise;
}

async function waitForGarminSync(statusElement, executionMode) {
    while (true) {
        let response;
        if (executionMode === 'browser_batches') {
            response = await fetch(`${GARMIN_API_BASE}/sync/step`, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRF-Token': getCsrfToken(),
                },
            });
        } else {
            await new Promise(resolve => setTimeout(resolve, 2000));
            response = await fetch(`${GARMIN_API_BASE}/sync/status`, {
                credentials: 'same-origin',
            });
        }
        const data = await readJsonResponse(response);

        if (!response.ok) {
            throw new Error(
                data.detail || 'Не удалось проверить состояние синхронизации Garmin.'
            );
        }

        if (data.status === 'queued' || data.status === 'running') {
            if (statusElement) {
                const stageMessage = data.stage === 'activities'
                    ? `Загрузка тренировок Garmin... (${data.activity_offset || 0})`
                    : data.stage === 'details'
                        ? 'Загрузка подробностей тренировок...'
                        : data.stage === 'metrics'
                            ? `Загрузка показателей Garmin... (${Math.min(
                                (data.metric_index || 0) + 1,
                                5
                            )}/5)`
                            : 'Синхронизация Garmin...';
                statusElement.textContent = data.status === 'queued'
                    ? 'Синхронизация Garmin ожидает запуска...'
                    : stageMessage;
            }
            if (executionMode === 'browser_batches') {
                await new Promise(resolve => setTimeout(resolve, 800));
            }
            continue;
        }

        if (data.status === 'idle') {
            throw new Error(
                'Состояние синхронизации потеряно. Проверьте Runtime Logs сервера.'
            );
        }

        return data;
    }
}

function calculateProfileAge(dateOfBirth) {
    if (!dateOfBirth) return '';
    const birthDate = new Date(`${dateOfBirth}T00:00:00`);
    if (Number.isNaN(birthDate.getTime())) return '';

    const today = dateInTimezone();
    let age = today.getFullYear() - birthDate.getFullYear();
    const birthdayNotReached =
        today.getMonth() < birthDate.getMonth()
        || (
            today.getMonth() === birthDate.getMonth()
            && today.getDate() < birthDate.getDate()
        );
    if (birthdayNotReached) age--;
    return age >= 0 ? String(age) : '';
}

function setCredentialConfigured(provider, configured, connectionStatus = null) {
    const status = document.getElementById(`${provider}CredentialStatus`);
    const deleteButton = document.getElementById(
        `delete${provider[0].toUpperCase()}${provider.slice(1)}CredentialBtn`
    );
    if (status) {
        if (!configured) {
            status.textContent = 'Не настроено';
        } else if (provider === 'garmin' && connectionStatus === 'connected') {
            status.textContent = 'Garmin подключён';
        } else if (provider === 'garmin') {
            status.textContent = 'Данные сохранены, синхронизация не выполнена';
        } else {
            status.textContent = 'Учётные данные сохранены';
        }
        status.classList.toggle('configured', configured);
    }
    if (deleteButton) deleteButton.disabled = !configured;
}


let athleteProfileSource = {};
let profileFieldIdCounter = 0;

const PROFILE_FIXED_FIELDS = [
    { section: 'performance_metrics', key: 'vo2max', id: 'profileVo2Max', type: 'number' },
    { section: 'performance_metrics', key: 'resting_heart_rate', id: 'profileRestingHeartRate', type: 'number' },
    { section: 'performance_metrics', key: 'max_heart_rate', id: 'profileMaxHeartRate', type: 'number' },
    { section: 'performance_metrics', key: 'threshold_heart_rate', id: 'profileThresholdHeartRate', type: 'number' },
    { section: 'performance_metrics', key: 'threshold_pace_seconds_per_km', id: 'profileThresholdPace', type: 'number' },
    { section: 'performance_metrics', key: 'body_fat_percentage', id: 'profileBodyFat', type: 'number' },
    { section: 'training_goals', key: 'event', id: 'profileGoalEvent', type: 'text' },
    { section: 'training_goals', key: 'target_date', id: 'profileGoalDate', type: 'text' },
    { section: 'training_goals', key: 'target_distance_km', id: 'profileGoalDistance', type: 'number' },
    { section: 'training_goals', key: 'target_result', id: 'profileGoalResult', type: 'text' },
    { section: 'training_goals', key: 'milestones', id: 'profileGoalMilestones', type: 'list' },
    { section: 'preferences', key: 'preferred_days', id: 'profilePreferredDays', type: 'list' },
    { section: 'preferences', key: 'preferred_time', id: 'profilePreferredTime', type: 'text' },
    { section: 'preferences', key: 'preferred_duration_minutes', id: 'profilePreferredDuration', type: 'number' },
    { section: 'preferences', key: 'preferred_workouts', id: 'profileFavoriteWorkouts', type: 'list' },
    { section: 'schedule_constraints', key: 'unavailable_days', id: 'profileUnavailableDays', type: 'list' },
    { section: 'schedule_constraints', key: 'max_weekly_sessions', id: 'profileMaxWeeklySessions', type: 'number' },
    { section: 'schedule_constraints', key: 'max_session_duration_minutes', id: 'profileMaxSessionDuration', type: 'number' },
    { section: 'schedule_constraints', key: 'available_equipment', id: 'profileAvailableEquipment', type: 'list' },
    { section: 'schedule_constraints', key: 'other_constraints', id: 'profileOtherConstraints', type: 'text' },
    { section: 'recovery_profile', key: 'average_sleep_hours', id: 'profileAverageSleep', type: 'number' },
    { section: 'recovery_profile', key: 'stress_level', id: 'profileStressLevel', type: 'number' },
    { section: 'recovery_profile', key: 'health_limitations', id: 'profileHealthLimitations', type: 'text' },
    { section: 'recovery_profile', key: 'post_workout_feeling', id: 'profilePostWorkoutFeeling', type: 'text' },
    { section: 'recovery_profile', key: 'notes', id: 'profileRecoveryNotes', type: 'text' }
];

function cloneProfileData(value) {
    if (value == null) return {};
    return JSON.parse(JSON.stringify(value));
}

function getProfileSection(section) {
    const value = athleteProfileSource[section];
    return value && typeof value === 'object' && !Array.isArray(value)
        ? value
        : {};
}

function createProfileFieldId() {
    profileFieldIdCounter += 1;
    if (window.crypto?.randomUUID) {
        return `field_${window.crypto.randomUUID()}`;
    }
    return `field_${Date.now()}_${profileFieldIdCounter}`;
}

function createProfileElement(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

function createProfileInput(labelText, type, value, property) {
    const wrapper = createProfileElement('div', 'form-group');
    const label = createProfileElement('label', '', labelText);
    const input = document.createElement(
        type === 'textarea' ? 'textarea' : 'input'
    );

    if (type !== 'textarea') input.type = type;
    input.className = 'form-input';
    input.dataset.profileEditorProperty = property;
    input.value = value == null ? '' : String(value);
    label.appendChild(input);
    wrapper.appendChild(label);
    return wrapper;
}

function isValidWeightMeasurement(item) {
    if (!item || typeof item !== 'object') return false;

    if (typeof item.date !== 'string'
        || !/^\d{4}-\d{2}-\d{2}$/.test(item.date)) {
        return false;
    }

    const parsedDate = new Date(`${item.date}T00:00:00Z`);
    if (Number.isNaN(parsedDate.getTime())
        || parsedDate.toISOString().slice(0, 10) !== item.date) {
        return false;
    }

    const value = Number(item.value_kg);
    return Number.isFinite(value) && value > 0;
}

function renderWeightHistory() {
    const list = document.getElementById('weightHistoryList');
    const chart = document.getElementById('weightHistoryChart');
    if (!list || !chart) return;

    list.replaceChildren();
    chart.replaceChildren();

    const metrics = getProfileSection('performance_metrics');
    const history = Array.isArray(metrics.weight_history)
        ? metrics.weight_history
        : [];

    const validHistory = history
        .map((measurement, originalIndex) => ({
            measurement,
            originalIndex
        }))
        .filter(entry => isValidWeightMeasurement(entry.measurement));

    validHistory.forEach(({ measurement, originalIndex }) => {
        const row = createProfileElement('div', 'profile-dynamic-item');
        const details = createProfileElement(
            'div',
            'profile-dynamic-item-details',
            `${measurement.date}: ${measurement.value_kg} кг`
        );
        const edit = createProfileElement('button', 'btn-secondary', 'Изменить');
        edit.type = 'button';
        edit.dataset.weightAction = 'edit';
        edit.dataset.weightIndex = String(originalIndex);
        const remove = createProfileElement('button', 'btn-secondary', 'Удалить');
        remove.type = 'button';
        remove.dataset.weightAction = 'delete';
        remove.dataset.weightIndex = String(originalIndex);
        const actions = createProfileElement('div', 'profile-field-actions');
        actions.append(edit, remove);
        row.append(details, actions);
        list.appendChild(row);
    });

    if (!validHistory.length) {
        chart.textContent = 'Пока нет корректных датированных измерений веса.';
        return;
    }

    const sorted = validHistory
        .map(entry => ({
            ...entry.measurement,
            originalIndex: entry.originalIndex
        }))
        .sort((a, b) => a.date.localeCompare(b.date)
            || a.originalIndex - b.originalIndex);

    const width = 520;
    const height = 180;
    const padding = 28;
    const values = sorted.map(item => Number(item.value_kg));
    const min = Math.min(...values);
    const max = Math.max(...values);
    const range = max - min || 1;

    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('role', 'img');
    svg.setAttribute('aria-label', 'График истории веса');

    const points = sorted.map((item, index) => {
        const x = sorted.length === 1
            ? width / 2
            : padding + index * (width - padding * 2) / (sorted.length - 1);
        const y = height - padding
            - ((Number(item.value_kg) - min) / range) * (height - padding * 2);
        return { x, y, item };
    });

    if (points.length > 1) {
        const line = document.createElementNS('http://www.w3.org/2000/svg', 'polyline');
        line.setAttribute('points', points.map(point => `${point.x},${point.y}`).join(' '));
        line.setAttribute('fill', 'none');
        line.setAttribute('stroke', 'currentColor');
        line.setAttribute('stroke-width', '2');
        svg.appendChild(line);
    }

    points.forEach(point => {
        const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        circle.setAttribute('cx', point.x);
        circle.setAttribute('cy', point.y);
        circle.setAttribute('r', '4');
        circle.setAttribute('fill', 'currentColor');
        const title = document.createElementNS('http://www.w3.org/2000/svg', 'title');
        title.textContent = `${point.item.date}: ${point.item.value_kg} кг`;
        circle.append(title);
        svg.appendChild(circle);
    });

    chart.appendChild(svg);
}

function renderWeightEditor(index = null) {
    const list = document.getElementById('weightHistoryList');
    if (!list) return;

    const history = getProfileSection('performance_metrics').weight_history || [];
    const existing = index == null ? null : history[index];
    const editor = createProfileElement('div', 'profile-field-editor');
    editor.dataset.weightEditor = 'true';
    editor.dataset.weightIndex = index == null ? '' : String(index);

    editor.appendChild(createProfileInput(
        'Дата измерения',
        'date',
        existing?.date || '',
        'weight-date'
    ));
    editor.appendChild(createProfileInput(
        'Вес, кг',
        'number',
        existing?.value_kg ?? '',
        'weight-value'
    ));

    const valueInput = editor.querySelector('[data-profile-editor-property="weight-value"]');
    valueInput.min = '0.1';
    valueInput.step = '0.1';

    const actions = createProfileElement('div', 'profile-field-actions');
    const save = createProfileElement('button', 'btn-secondary', 'Сохранить измерение');
    save.type = 'button';
    save.dataset.weightAction = 'save';
    const cancel = createProfileElement('button', 'btn-secondary', 'Отмена');
    cancel.type = 'button';
    cancel.dataset.weightAction = 'cancel';
    actions.append(save, cancel);
    editor.appendChild(actions);
    list.replaceChildren(editor);
}

function handleWeightAction(event) {
    const button = event.target.closest('[data-weight-action]');
    if (!button) return;

    const action = button.dataset.weightAction;
    const editor = button.closest('[data-weight-editor]');
    const metrics = getProfileSection('performance_metrics');
    const history = Array.isArray(metrics.weight_history)
        ? [...metrics.weight_history]
        : [];

    if (action === 'cancel') {
        renderWeightHistory();
        return;
    }

    if (action === 'save') {
        const date = editor.querySelector('[data-profile-editor-property="weight-date"]').value;
        const value = Number(
            editor.querySelector('[data-profile-editor-property="weight-value"]').value
        );

        if (!date || !Number.isFinite(value) || value <= 0) {
            showSettingsMessage(
                'profileFormMessage',
                'Укажите дату и положительный вес.',
                true
            );
            return;
        }

        const rawIndex = editor.dataset.weightIndex;
        const index = rawIndex === '' ? -1 : Number(rawIndex);
        const previous = index >= 0 ? history[index] : {};
        const measurement = {
            ...previous,
            id: previous.id || createProfileFieldId(),
            date,
            value_kg: value
        };

        if (index >= 0) history[index] = measurement;
        else history.push(measurement);

        metrics.weight_history = history;
        athleteProfileSource.performance_metrics = metrics;
        renderWeightHistory();
        return;
    }

    const index = Number(button.dataset.weightIndex);
    if (!Number.isInteger(index) || index < 0 || index >= history.length) return;

    if (action === 'edit') {
        renderWeightEditor(index);
    } else if (action === 'delete') {
        history.splice(index, 1);
        metrics.weight_history = history;
        athleteProfileSource.performance_metrics = metrics;
        renderWeightHistory();
    }
}

function updateTrainingLevelInput() {
    const levelSelect = document.getElementById('profileTrainingLevel');
    const customInput = document.getElementById('profileTrainingLevelCustom');
    if (!levelSelect || !customInput) return;
    const isCustom = levelSelect.value === '__custom__';
    customInput.hidden = !isCustom;
    customInput.required = false;
    if (!isCustom) customInput.value = '';
}

function fillAthleteProfile(profile = {}) {
    athleteProfileSource = cloneProfileData(profile || {});

    const setValue = (id, value) => {
        const element = document.getElementById(id);
        if (element) element.value = value ?? '';
    };

    const sports = getProfileSection('sports_experience');
    const goals = getProfileSection('training_goals');
    const metrics = getProfileSection('performance_metrics');

    PROFILE_FIXED_FIELDS.forEach(({ section, key, id }) => {
        const value = getProfileSection(section)[key];
        setValue(
            id,
            Array.isArray(value) ? value.join(', ') : value
        );
    });

    setValue('profileDateOfBirth', athleteProfileSource.date_of_birth);
    setValue(
        'profileAge',
        athleteProfileSource.age
            ?? calculateProfileAge(athleteProfileSource.date_of_birth)
    );
    setValue('profileSex', athleteProfileSource.sex);
    setValue('profileAgeGroup', athleteProfileSource.age_group);
    setValue('profileHeight', athleteProfileSource.height_cm);

    const history = Array.isArray(metrics.weight_history)
        ? metrics.weight_history
        : [];
    const latest = history.reduce((current, item, index) => {
        if (!item || !item.date || !Number.isFinite(Number(item.value_kg))) {
            return current;
        }
        if (!current || item.date > current.date
            || (item.date === current.date && index > current.index)) {
            return { ...item, index };
        }
        return current;
    }, null);

    setValue(
        'profileWeight',
        latest ? latest.value_kg : athleteProfileSource.weight_kg
    );
    setValue('profileMainSport', sports.main_sport);
    setValue(
        'profileSportYears',
        sports.years ?? sports.years_experience
    );
    setValue(
        'profileWeeklyTrainingFrequency',
        sports.weekly_frequency ?? sports.training_frequency_per_week
    );
    setValue(
        'profileCompetitionExperience',
        typeof sports.competition_experience === 'string'
            ? sports.competition_experience
            : ''
    );
    const otherSports = Array.isArray(sports.other_sports)
        ? sports.other_sports
        : typeof sports.other_sports === 'string'
            ? [sports.other_sports]
            : [];
    setValue('profileOtherSports', otherSports.join(', '));
    const levelSelect = document.getElementById('profileTrainingLevel');
    const customLevel = document.getElementById('profileTrainingLevelCustom');
    if (levelSelect) {
        const knownLevel = [...levelSelect.options].some(
            option => option.value === sports.level
        );
        levelSelect.value = knownLevel
            ? sports.level
            : sports.level ? '__custom__' : '';
    }
    if (customLevel) customLevel.value =
        levelSelect?.value === '__custom__' ? sports.level : '';
    updateTrainingLevelInput();
    setValue('profilePrimaryGoal', goals.primary);

    renderWeightHistory();
}

function buildAthleteProfilePayload() {
    const payload = cloneProfileData(athleteProfileSource);

    const read = id => document.getElementById(id)?.value ?? '';
    const optionalNumber = id => {
        const value = read(id);
        if (value.trim() === '') return null;
        const number = Number(value);
        if (!Number.isFinite(number) || number <= 0) {
            throw new Error(`Поле «${id}» должно быть положительным числом.`);
        }
        return number;
    };

    payload.date_of_birth = read('profileDateOfBirth') || null;
    payload.sex = read('profileSex') || null;
    payload.age_group = read('profileAgeGroup').trim() || null;
    payload.height_cm = optionalNumber('profileHeight');

    const sports = cloneProfileData(payload.sports_experience);
    const mainSport = read('profileMainSport').trim();
    const trainingLevelSelect = read('profileTrainingLevel');
    const trainingLevel = trainingLevelSelect === '__custom__'
        ? read('profileTrainingLevelCustom').trim()
        : trainingLevelSelect.trim();

    if (mainSport) sports.main_sport = mainSport;
    else delete sports.main_sport;
    if (trainingLevel) sports.level = trainingLevel;
    else delete sports.level;

    const yearsValue = read('profileSportYears').trim();
    if (yearsValue) {
        const years = Number(yearsValue);
        if (!Number.isFinite(years) || years < 0) {
            throw new Error('Стаж должен быть числом не меньше нуля.');
        }
        sports.years = years;
    } else {
        delete sports.years;
    }

    const frequencyValue = read('profileWeeklyTrainingFrequency').trim();
    if (frequencyValue) {
        const frequency = Number(frequencyValue);
        if (!Number.isInteger(frequency) || frequency < 1 || frequency > 21) {
            throw new Error('Укажите от 1 до 21 тренировки в неделю.');
        }
        sports.weekly_frequency = frequency;
    } else {
        delete sports.weekly_frequency;
    }

    const competitionExperience = read('profileCompetitionExperience').trim();
    if (competitionExperience) {
        sports.competition_experience = competitionExperience;
    } else {
        delete sports.competition_experience;
    }

    const otherSports = read('profileOtherSports')
        .split(',')
        .map(sport => sport.trim())
        .filter(Boolean);
    if (otherSports.length) sports.other_sports = otherSports;
    else delete sports.other_sports;

    payload.sports_experience = Object.keys(sports).length ? sports : null;

    const goals = cloneProfileData(payload.training_goals);
    const primaryGoal = read('profilePrimaryGoal').trim();
    if (primaryGoal) goals.primary = primaryGoal;
    else delete goals.primary;
    payload.training_goals = Object.keys(goals).length ? goals : null;

    const metrics = cloneProfileData(payload.performance_metrics);
    const history = Array.isArray(metrics.weight_history)
        ? metrics.weight_history
        : [];

    const validHistory = history
        .map((item, index) => ({ item, index }))
        .filter(entry => isValidWeightMeasurement(entry.item));

    if (validHistory.length) {
        const latest = validHistory.reduce((current, entry) => {
            const item = entry.item;
            if (!current || item.date > current.item.date
                || (item.date === current.item.date
                    && entry.index > current.index)) {
                return entry;
            }
            return current;
        }, null);

        payload.weight_kg = Number(latest.item.value_kg);
    } else if (Array.isArray(metrics.weight_history)
        && metrics.weight_history.length === 0) {
        payload.weight_kg = null;
    } else {
        payload.weight_kg = optionalNumber('profileWeight');
    }

    payload.performance_metrics = Object.keys(metrics).length ? metrics : null;

    for (const section of [
        'preferences',
        'schedule_constraints',
        'recovery_profile'
    ]) {
        const object = cloneProfileData(payload[section]);
        payload[section] = Object.keys(object).length ? object : null;
    }

    const updatedSections = new Map();
    PROFILE_FIXED_FIELDS.forEach(({ section, key, id, type }) => {
        const object = updatedSections.get(section)
            || cloneProfileData(payload[section]);
        const value = read(id).trim();
        const element = document.getElementById(id);
        const label = document.querySelector(`label[for="${id}"]`)
            ?.textContent.trim() || id;

        if (value && element && !element.validity.valid) {
            throw new Error(`Проверьте значение поля «${label}».`);
        }

        if (!value) {
            delete object[key];
        } else if (type === 'number') {
            const number = Number(value);
            if (!Number.isFinite(number) || number < 0) {
                throw new Error(`Поле «${label}» должно быть числом не меньше нуля.`);
            }
            object[key] = number;
        } else if (type === 'list') {
            const values = value.split(/[,;\n]/).map(item => item.trim()).filter(Boolean);
            if (values.length) object[key] = values;
            else delete object[key];
        } else {
            object[key] = value;
        }

        updatedSections.set(section, object);
    });
    updatedSections.forEach((object, section) => {
        payload[section] = Object.keys(object).length ? object : null;
    });

    return payload;
}

function initWeightHistory() {
    const form = document.getElementById('athleteProfileForm');
    if (!form || form.dataset.weightHistoryInitialized === 'true') return;
    form.dataset.weightHistoryInitialized = 'true';

    form.addEventListener('click', handleWeightAction);

    document.getElementById('addWeightMeasurementBtn')?.addEventListener(
        'click',
        () => renderWeightEditor()
    );
}

async function loadAthleteProfile() {
    fillAthleteProfile();
    const message = 'Загрузка профиля...';
    showSettingsMessage('profileFormMessage', message);
    try {
        const response = await fetch(`${API_BASE}/profile`, {
            credentials: 'same-origin',
        });
        if (response.status === 404) {
            fillAthleteProfile();
            showSettingsMessage('profileFormMessage', '');
            return;
        }
        const profile = await readApiResponse(response);
        fillAthleteProfile(profile);
        showSettingsMessage('profileFormMessage', '');
    } catch (error) {
        showSettingsMessage(
            'profileFormMessage',
            error.message || 'Не удалось загрузить профиль.',
            true
        );
    }
}

async function loadCredentialStatuses() {
    const requests = [
        {
            provider: 'gemini',
            url: '/api/v1/user-credentials/gemini',
        },
        {
            provider: 'garmin',
            url: `${GARMIN_API_BASE}/credentials`,
        },
    ];

    await Promise.all(requests.map(async ({ provider, url }) => {
        setCredentialConfigured(provider, false);
        const statusElement = document.getElementById(
            `${provider}CredentialStatus`
        );
        if (statusElement) statusElement.textContent = 'Проверка подключения...';
        try {
            const response = await fetch(url, {
                credentials: 'same-origin',
            });
            const status = await readApiResponse(response);
            setCredentialConfigured(
                provider,
                Boolean(status.configured),
                status.status
            );
        } catch (error) {
            showSettingsMessage(
                `${provider}CredentialMessage`,
                error.message || 'Не удалось проверить подключение.',
                true
            );
            const status = document.getElementById(`${provider}CredentialStatus`);
            if (status) status.textContent = 'Не удалось проверить состояние';
        }
    }));
    await loadGarminAutoSyncSettings();
}

async function loadGarminAutoSyncSettings() {
    try {
        const response = await fetch(`${GARMIN_API_BASE}/auto-sync`, {
            credentials: 'same-origin',
        });
        const settings = await readApiResponse(response);
        const enabled = document.getElementById('garminAutoSyncEnabled');
        const time1 = document.getElementById('garminAutoSyncTime1');
        const time2 = document.getElementById('garminAutoSyncTime2');
        const hint = document.getElementById('garminAutoSyncHint');
        if (enabled) {
            enabled.checked = Boolean(settings.enabled);
            enabled.dataset.savedValue = String(Boolean(settings.enabled));
            enabled.disabled = !settings.configured;
        }
        if (time1) time1.value = settings.time_1;
        if (time2) time2.value = settings.time_2;
        if (time1) time1.disabled = !settings.configured;
        if (time2) time2.disabled = !settings.configured;
        if (hint) {
            hint.textContent = settings.configured
                ? 'Расписание использует часовой пояс аккаунта.'
                : 'Сначала сохраните данные Garmin Connect.';
        }
    } catch (error) {
        showSettingsMessage(
            'garminAutoSyncMessage',
            error.message || 'Не удалось загрузить расписание Garmin.',
            true
        );
    }
}


async function saveAthleteProfile(event) {
    event.preventDefault();
    const button = document.getElementById('saveAthleteProfileBtn');
    if (button) button.disabled = true;
    showSettingsMessage('profileFormMessage', 'Сохранение профиля...');

    try {
        const payload = buildAthleteProfilePayload();
        const response = await fetch(`${API_BASE}/profile`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify(payload),
        });
        const savedProfile = await readApiResponse(response);
        fillAthleteProfile(savedProfile);
        showSettingsMessage('profileFormMessage', 'Профиль сохранён.');
    } catch (error) {
        showSettingsMessage(
            'profileFormMessage',
            error.message || 'Не удалось сохранить профиль.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

async function saveGeminiCredential(event) {
    event.preventDefault();
    if (!isSecureCredentialTransport()) {
        showSettingsMessage(
            'geminiCredentialMessage',
            'Для отправки ключа откройте приложение через HTTPS.',
            true
        );
        return;
    }

    const input = document.getElementById('geminiApiKey');
    const apiKey = input?.value.trim();
    if (!apiKey) {
        showSettingsMessage('geminiCredentialMessage', 'Введите Gemini API Key.', true);
        return;
    }

    const button = document.getElementById('saveGeminiCredentialBtn');
    if (button) button.disabled = true;
    showSettingsMessage('geminiCredentialMessage', 'Сохранение ключа...');
    try {
        const response = await fetch('/api/v1/user-credentials/gemini', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify({ api_key: apiKey }),
        });
        const result = await readApiResponse(response);
        setCredentialConfigured('gemini', Boolean(result.configured));
        input.value = '';
        showSettingsMessage('geminiCredentialMessage', 'Ключ сохранён.');
    } catch (error) {
        showSettingsMessage(
            'geminiCredentialMessage',
            error.message || 'Не удалось сохранить ключ.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

async function saveGarminCredential(event) {
    event.preventDefault();
    if (!isSecureCredentialTransport()) {
        showSettingsMessage(
            'garminCredentialMessage',
            'Для отправки учётных данных откройте приложение через HTTPS.',
            true
        );
        return;
    }

    const emailInput = document.getElementById('garminEmail');
    const passwordInput = document.getElementById('garminPassword');
    const email = emailInput?.value.trim();
    const password = passwordInput?.value;
    if (!email || !password) {
        showSettingsMessage(
            'garminCredentialMessage',
            'Введите Garmin Email и Password.',
            true
        );
        return;
    }

    const button = document.getElementById('saveGarminCredentialBtn');
    if (button) button.disabled = true;
    showSettingsMessage('garminCredentialMessage', 'Сохранение данных...');
    try {
        const response = await fetch(`${GARMIN_API_BASE}/credentials`, {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify({ email, password }),
        });
        await readApiResponse(response);
        setCredentialConfigured('garmin', true);
        emailInput.value = '';
        passwordInput.value = '';
        await loadGarminAutoSyncSettings();
        showSettingsMessage('garminCredentialMessage', 'Данные Garmin сохранены.');
    } catch (error) {
        showSettingsMessage(
            'garminCredentialMessage',
            error.message || 'Не удалось сохранить данные Garmin.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

async function saveGarminAutoSyncSettings(event) {
    event.preventDefault();
    const time1 = document.getElementById('garminAutoSyncTime1')?.value;
    const time2 = document.getElementById('garminAutoSyncTime2')?.value;
    const enabled = document.getElementById('garminAutoSyncEnabled');
    if (!time1 || !time2 || time1 === time2) {
        showSettingsMessage(
            'garminAutoSyncMessage',
            'Укажите два разных времени синхронизации.',
            true
        );
        return;
    }

    const button = document.getElementById('saveGarminAutoSyncBtn');
    if (button) button.disabled = true;
    showSettingsMessage('garminAutoSyncMessage', 'Сохранение расписания...');
    try {
        const response = await fetch(`${GARMIN_API_BASE}/auto-sync`, {
            method: 'PUT',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify({
                enabled: enabled.checked,
                time_1: time1,
                time_2: time2,
            }),
        });
        const savedSettings = await readApiResponse(response);
        enabled.checked = Boolean(savedSettings.enabled);
        enabled.dataset.savedValue = String(Boolean(savedSettings.enabled));
        showSettingsMessage('garminAutoSyncMessage', 'Расписание Garmin сохранено.');
    } catch (error) {
        if (enabled.dataset.savedValue != null) {
            enabled.checked = enabled.dataset.savedValue === 'true';
        }
        showSettingsMessage(
            'garminAutoSyncMessage',
            error.message || 'Не удалось сохранить расписание Garmin.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

async function deleteCredential(provider) {
    if (!isSecureCredentialTransport()) {
        showSettingsMessage(
            `${provider}CredentialMessage`,
            'Для изменения учётных данных откройте приложение через HTTPS.',
            true
        );
        return;
    }

    const url = provider === 'gemini'
        ? '/api/v1/user-credentials/gemini'
        : `${GARMIN_API_BASE}/credentials`;
    const buttonId = provider === 'gemini'
        ? 'deleteGeminiCredentialBtn'
        : 'deleteGarminCredentialBtn';
    const button = document.getElementById(buttonId);
    if (button) button.disabled = true;
    showSettingsMessage(`${provider}CredentialMessage`, 'Удаление данных...');
    try {
        const response = await fetch(url, {
            method: 'DELETE',
            credentials: 'same-origin',
            headers: { 'X-CSRF-Token': getCsrfToken() },
        });
        await readApiResponse(response);
        setCredentialConfigured(provider, false);
        if (provider === 'garmin') await loadGarminAutoSyncSettings();
        showSettingsMessage(
            `${provider}CredentialMessage`,
            provider === 'gemini' ? 'Ключ удалён.' : 'Данные Garmin удалены.'
        );
    } catch (error) {
        showSettingsMessage(
            `${provider}CredentialMessage`,
            error.message || 'Не удалось удалить учётные данные.',
            true
        );
        if (button) button.disabled = false;
    }
}

async function changeAccountPassword(event) {
    event.preventDefault();
    if (!isSecureCredentialTransport()) {
        showSettingsMessage(
            'accountPasswordMessage',
            'Для изменения пароля откройте приложение через HTTPS.',
            true
        );
        return;
    }

    const currentPasswordInput = document.getElementById('accountCurrentPassword');
    const newPasswordInput = document.getElementById('accountNewPassword');
    const currentPassword = currentPasswordInput?.value || '';
    const newPassword = newPasswordInput?.value || '';
    if (newPassword.length < 12) {
        showSettingsMessage(
            'accountPasswordMessage',
            'Новый пароль должен содержать не менее 12 символов.',
            true
        );
        return;
    }

    const button = document.getElementById('changeAccountPasswordBtn');
    if (button) button.disabled = true;
    showSettingsMessage('accountPasswordMessage', 'Обновление пароля...');
    try {
        const response = await fetch('/api/v1/auth/password', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify({
                current_password: currentPassword,
                new_password: newPassword,
            }),
        });
        await readApiResponse(response);
        document.getElementById('accountPasswordForm')?.reset();
        showSettingsMessage('accountPasswordMessage', 'Пароль изменён.');
    } catch (error) {
        showSettingsMessage(
            'accountPasswordMessage',
            error.message || 'Не удалось изменить пароль.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

async function deleteAccount() {
    if (!isSecureCredentialTransport()) {
        showSettingsMessage(
            'accountDeleteMessage',
            'Для удаления аккаунта откройте приложение через HTTPS.',
            true
        );
        return;
    }

    const passwordInput = document.getElementById('accountDeletePassword');
    const currentPassword = passwordInput?.value || '';
    if (!currentPassword) {
        showSettingsMessage(
            'accountDeleteMessage',
            'Введите текущий пароль для подтверждения.',
            true
        );
        return;
    }

    const confirmed = window.confirm(
        'Удалить аккаунт и ВСЕ связанные данные без возможности восстановления?'
    );
    if (!confirmed) return;

    const button = document.getElementById('deleteAccountBtn');
    if (button) button.disabled = true;
    showSettingsMessage('accountDeleteMessage', 'Удаление аккаунта...');
    try {
        const response = await fetch('/api/v1/auth/account/delete', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            },
            body: JSON.stringify({ current_password: currentPassword }),
        });
        await readApiResponse(response);

        currentUser = null;
        resetProfileSettingsForUnauthenticatedUser();
        showSettingsMessage(
            'accountDeleteMessage',
            'Аккаунт и связанные данные удалены.'
        );
        const modal = document.getElementById('profileSettingsModal');
        if (modal) modal.style.display = 'none';
        await checkAuthStatus();
    } catch (error) {
        showSettingsMessage(
            'accountDeleteMessage',
            error.message || 'Не удалось удалить аккаунт.',
            true
        );
    } finally {
        if (button) button.disabled = false;
    }
}

function initProfileSettings() {
    const modal = document.getElementById('profileSettingsModal');
    const openButton = document.getElementById('profileSettingsBtn');
    const closeButton = document.getElementById('closeProfileSettingsModal');
    const profileForm = document.getElementById('athleteProfileForm');
    const geminiForm = document.getElementById('geminiCredentialForm');
    const garminForm = document.getElementById('garminCredentialForm');
    const garminAutoSyncForm = document.getElementById('garminAutoSyncForm');
    const accountPasswordForm = document.getElementById('accountPasswordForm');

    if (!modal || !openButton) return;

    const openModal = async () => {
        const user = currentUser ? await checkAuthStatus() : null;
        if (!user) {
            const authModal = document.getElementById('authModal');
            const loginError = document.getElementById('loginError');
            if (authModal) authModal.style.display = 'flex';
            if (loginError) {
                loginError.textContent = 'Войдите, чтобы управлять профилем и подключениями.';
                loginError.style.display = 'block';
            }
            return;
        }
        modal.style.display = 'flex';
        await Promise.all([loadAthleteProfile(), loadCredentialStatuses()]);
    };

    openButton.addEventListener('click', openModal);
    closeButton?.addEventListener('click', () => {
        modal.style.display = 'none';
    });
    modal.addEventListener('click', event => {
        if (event.target === modal) modal.style.display = 'none';
    });
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape' && modal.style.display === 'flex') {
            modal.style.display = 'none';
        }
    });

    document.querySelectorAll('[data-profile-tab]').forEach(button => {
        button.addEventListener('click', () => {
            const selectedTab = button.dataset.profileTab;
            document.querySelectorAll('[data-profile-tab]').forEach(tab => {
                const isSelected = tab === button;
                tab.classList.toggle('active', isSelected);
                tab.setAttribute('aria-selected', String(isSelected));
            });
            document.getElementById('profileTabPanel').hidden =
                selectedTab !== 'profile';
            document.getElementById('connectionsTabPanel').hidden =
                selectedTab !== 'connections';
        });
    });

    document.getElementById('profileDateOfBirth')?.addEventListener('input', event => {
        const age = document.getElementById('profileAge');
        if (age) age.value = calculateProfileAge(event.target.value);
    });
    document.getElementById('profileTrainingLevel')?.addEventListener(
        'change',
        updateTrainingLevelInput
    );

    initWeightHistory();
    profileForm?.addEventListener('submit', saveAthleteProfile);
    geminiForm?.addEventListener('submit', saveGeminiCredential);
    garminForm?.addEventListener('submit', saveGarminCredential);
    document.getElementById('garminAutoSyncEnabled')?.addEventListener(
        'change',
        () => garminAutoSyncForm?.requestSubmit()
    );
    garminAutoSyncForm?.addEventListener('submit', saveGarminAutoSyncSettings);
    accountPasswordForm?.addEventListener('submit', changeAccountPassword);
    document.getElementById('deleteAccountBtn')?.addEventListener(
        'click',
        deleteAccount
    );
    document.getElementById('deleteGeminiCredentialBtn')?.addEventListener(
        'click',
        () => deleteCredential('gemini')
    );
    document.getElementById('deleteGarminCredentialBtn')?.addEventListener(
        'click',
        () => deleteCredential('garmin')
    );
}

function initAddWorkout() {
    const modal = document.getElementById('addWorkoutModal');
    const openButton = document.getElementById('addWorkoutBtn');
    const closeButton = document.getElementById('closeAddWorkoutModal');
    const form = document.getElementById('addWorkoutForm');

    if (!modal || !openButton || !form) return;

    openButton.addEventListener('click', () => {
        if (!currentUser) {
            document.getElementById('authModal')?.style.setProperty('display', 'flex');
            return;
        }
        showSettingsMessage('addWorkoutMessage', '');
        modal.style.display = 'flex';
        document.getElementById('workoutTitle')?.focus();
    });

    closeButton?.addEventListener('click', () => {
        modal.style.display = 'none';
    });
    modal.addEventListener('click', event => {
        if (event.target === modal) modal.style.display = 'none';
    });

    form.addEventListener('submit', async event => {
        event.preventDefault();
        const button = document.getElementById('saveWorkoutBtn');
        if (button) button.disabled = true;
        showSettingsMessage('addWorkoutMessage', 'Сохранение тренировки...');

        try {
            const numberValue = id => {
                const raw = document.getElementById(id)?.value;
                return raw === '' || raw == null ? null : Number(raw);
            };
            const localStart = document.getElementById('workoutStartedAt')?.value;
            const startedAt = localDateTimeToIso(localStart);
            const durationMinutes = numberValue('workoutDuration');
            const distanceKilometers = numberValue('workoutDistance');
            const payload = {
                title: document.getElementById('workoutTitle')?.value.trim(),
                training_type: document.getElementById('workoutType')?.value || null,
                status: document.getElementById('workoutStatus')?.value || 'completed',
                started_at: startedAt,
                duration_seconds: durationMinutes == null
                    ? null
                    : Math.round(durationMinutes * 60),
                distance_meters: distanceKilometers == null
                    ? null
                    : distanceKilometers * 1000,
                calories: numberValue('workoutCalories'),
                avg_heart_rate: numberValue('workoutAvgHeartRate'),
                max_heart_rate: numberValue('workoutMaxHeartRate'),
                perceived_exertion: numberValue('workoutPerceivedExertion'),
                notes: document.getElementById('workoutNotes')?.value.trim() || null,
            };
            const response = await fetch(WORKOUTS_API_BASE, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': getCsrfToken(),
                },
                body: JSON.stringify(payload),
            });
            await readApiResponse(response);
            form.reset();
            showSettingsMessage('addWorkoutMessage', 'Тренировка сохранена.');
            await fetchWorkouts();
            await checkAuthStatus();
        } catch (error) {
            showSettingsMessage(
                'addWorkoutMessage',
                error.message || 'Не удалось сохранить тренировку.',
                true
            );
        } finally {
            if (button) button.disabled = false;
        }
    });
}

function resetProfileSettingsForUnauthenticatedUser() {
    athleteProfileSource = {};
    const modal = document.getElementById('profileSettingsModal');
    if (modal) modal.style.display = 'none';
    document.getElementById('athleteProfileForm')?.reset();
    document.getElementById('accountPasswordForm')?.reset();
    const accountDeletePassword = document.getElementById('accountDeletePassword');
    if (accountDeletePassword) accountDeletePassword.value = '';
    document.getElementById('geminiCredentialForm')?.reset();
    document.getElementById('garminCredentialForm')?.reset();
    document.getElementById('garminAutoSyncForm')?.reset();
    const autoSync = document.getElementById('garminAutoSyncEnabled');
    if (autoSync) autoSync.disabled = true;
    const autoSyncTime1 = document.getElementById('garminAutoSyncTime1');
    const autoSyncTime2 = document.getElementById('garminAutoSyncTime2');
    if (autoSyncTime1) autoSyncTime1.value = '07:00';
    if (autoSyncTime2) autoSyncTime2.value = '22:00';
    fillAthleteProfile();
    setCredentialConfigured('gemini', false);
    setCredentialConfigured('garmin', false);
    showSettingsMessage('profileFormMessage', '');
    showSettingsMessage('geminiCredentialMessage', '');
    showSettingsMessage('garminCredentialMessage', '');
    showSettingsMessage('garminAutoSyncMessage', '');
}

let currentViewMode = 'week'; // текущий режим по умолчанию
let selectedDateGlobal = new Date();
let garminRequestId = 0;
let activityWorkouts = [];
let workoutsByDate = new Map();
let workoutsRequestId = 0;

async function fetchWorkouts() {
    const requestId = ++workoutsRequestId;
    const status = document.getElementById('activityDiaryStatus');

    if (!currentUser) {
        activityWorkouts = [];
        workoutsByDate = new Map();
        renderCalendar(currentViewMode);
        return;
    }

    try {
        const pageSize = 200;
        const workouts = [];
        let offset = 0;

        while (true) {
            const response = await fetch(
                `${WORKOUTS_API_BASE}?limit=${pageSize}&offset=${offset}`,
                { credentials: 'same-origin' }
            );
            const page = await readApiResponse(response);

            if (!Array.isArray(page)) {
                throw new Error('Сервер вернул некорректный список тренировок.');
            }

            workouts.push(...page);
            if (page.length < pageSize) break;
            offset += pageSize;
        }

        if (requestId !== workoutsRequestId) return;

        activityWorkouts = workouts;
        workoutsByDate = new Map();
        for (const workout of activityWorkouts) {
            const dateKey = getWorkoutDateKey(workout);
            if (!dateKey) continue;
            workoutsByDate.set(
                dateKey,
                [...(workoutsByDate.get(dateKey) || []), workout]
            );
        }

        if (status) status.textContent = '';
        renderCalendar(currentViewMode);
    } catch (error) {
        if (requestId !== workoutsRequestId) return;
        console.error('Failed to load activity diary workouts:', error);
        if (status) {
            status.textContent = 'Не удалось загрузить тренировки. Попробуйте обновить страницу.';
        }
    }
}

function getWorkoutDateKey(workout) {
    const value = workout.started_at || workout.scheduled_time;
    if (!value) return null;

    return dateKeyInTimezone(value);
}

function getWorkoutsForDate(date) {
    return workoutsByDate.get(formatDateISO(date)) || [];
}

function appendWorkoutDetail(parent, label, value) {
    if (value == null || value === '') return;
    const detail = document.createElement('span');
    detail.textContent = `${label}: ${value}`;
    parent.appendChild(detail);
}

function showWorkoutEntries(list, date) {
    const workouts = getWorkoutsForDate(date);
    if (workouts.length === 0) {
        const empty = document.createElement('p');
        empty.className = 'activity-diary-empty';
        empty.textContent = 'На эту дату тренировок нет.';
        list.appendChild(empty);
        return;
    }

    for (const workout of workouts) {
        const entry = document.createElement('article');
        entry.className = 'activity-entry';

        const heading = document.createElement('h4');
        heading.textContent = workout.title || 'Тренировка';
        entry.appendChild(heading);

        const source = document.createElement('p');
        source.className = 'activity-entry-source';
        source.textContent = workout.external_id ? 'Garmin' : 'Добавлено вручную';
        entry.appendChild(source);

        const details = document.createElement('div');
        details.className = 'activity-entry-details';
        const startedAt = workout.started_at || workout.scheduled_time;
        if (startedAt) {
            const time = new Date(
                /(?:Z|[+-]\d{2}:?\d{2})$/i.test(startedAt)
                    ? startedAt
                    : `${startedAt}Z`
            );
            if (!Number.isNaN(time.getTime())) {
                appendWorkoutDetail(
                    details,
                    'Время',
                    time.toLocaleTimeString(getInterfaceLocale(), {
                        timeZone: getAccountTimezone(),
                        hour: '2-digit',
                        minute: '2-digit',
                    })
                );
            }
        }
        if (workout.training_type) {
            appendWorkoutDetail(details, 'Вид', workout.training_type);
        }
        if (workout.status) {
            appendWorkoutDetail(
                details,
                'Статус',
                workout.status === 'completed'
                    ? 'Выполнена'
                    : workout.status === 'planned'
                        ? 'Запланирована'
                        : workout.status
            );
        }
        if (workout.duration_seconds != null) {
            appendWorkoutDetail(
                details,
                'Длительность',
                `${Math.round(workout.duration_seconds / 60)} мин`
            );
        }
        if (workout.distance_meters != null) {
            appendWorkoutDetail(
                details,
                'Расстояние',
                `${(workout.distance_meters / 1000).toFixed(2)} км`
            );
        }
        appendWorkoutDetail(details, 'Калории', workout.calories);
        appendWorkoutDetail(details, 'Средний пульс', workout.avg_heart_rate);
        if (details.childElementCount) entry.appendChild(details);

        if (workout.notes || workout.description) {
            const notes = document.createElement('p');
            notes.className = 'activity-entry-notes';
            notes.textContent = workout.notes || workout.description;
            entry.appendChild(notes);
        }

        if (workout.id != null) {
            const detailsLink = document.createElement('a');
            detailsLink.className = 'activity-entry-details-link';
            detailsLink.href = `/activity.html?workout_id=${encodeURIComponent(workout.id)}`;
            detailsLink.textContent = 'Подробная информация';
            entry.appendChild(detailsLink);
        }

        list.appendChild(entry);
    }
}

function formatDateISO(dateObj) {
    const year = dateObj.getFullYear();
    const month = String(dateObj.getMonth() + 1).padStart(2, '0');
    const day = String(dateObj.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
}

function formatMetricValue(value, unit, fallback = 'Нет данных') {
    if (value == null) return fallback;
    return `${value} ${unit}`;
}

function formatGarminTimestamp(value, label = 'Синхронизация') {
    if (!value) {
        return 'Время получения неизвестно';
    }

    const timestamp = new Date(value);

    if (Number.isNaN(timestamp.getTime())) {
        return 'Время получения неизвестно';
    }

    const formatted = new Intl.DateTimeFormat(getInterfaceLocale(), {
        timeZone: getAccountTimezone(),
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23',
    }).format(timestamp);

    return `${label}: ${formatted}`;
}

// Установка текущей даты
function initDate() {
    const options = { weekday: 'long', month: 'short', day: 'numeric' };
    const today = dateInTimezone();
    const el = document.getElementById('currentDate');
    if (el) {
        el.textContent = today.toLocaleDateString(getInterfaceLocale(), options);
    }
}

function getLocalDateInputValue(date = dateInTimezone()) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
}

function fillWellbeingForm(data) {
    const form = document.getElementById('wellbeingForm');
    if (!form) return;

    for (const input of form.querySelectorAll('[name]')) {
        const measurement = data.measurements?.[input.name];
        input.value = measurement?.value == null
            ? ''
            : String(measurement.value);
    }

    const sources = new Set(
        Object.values(data.measurements || {}).map(item => item.source)
    );
    const sourceStatus = document.getElementById('wellbeingSourceStatus');
    if (sourceStatus) {
        const sourceNames = {
            manual: 'ручной ввод',
            garmin_connect: 'Garmin Connect',
        };
        const sourceLabels = [...sources].map(
            source => sourceNames[source] || source
        );
        sourceStatus.textContent = sources.size
            ? `Источник сохранённых показателей: ${sourceLabels.join(', ')}`
            : 'На эту дату показателей нет. Источник новых значений: ручной ввод.';
    }
}

function setWellbeingAccess(enabled) {
    const form = document.getElementById('wellbeingForm');
    const dateInput = document.getElementById('wellbeingDate');
    if (form) {
        for (const input of form.querySelectorAll('input, select, button')) {
            input.disabled = !enabled;
        }
    }
    if (dateInput) dateInput.disabled = !enabled;
}

async function loadDailyWellbeing() {
    const dateInput = document.getElementById('wellbeingDate');
    const status = document.getElementById('wellbeingMessage');
    if (!dateInput || !currentUser) {
        if (status) {
            status.textContent = 'Войдите, чтобы сохранять самочувствие.';
        }
        return;
    }

    const requestedDate = dateInput.value;
    if (!requestedDate) return;

    try {
        const response = await fetch(
            `${WELLBEING_API_BASE}?date=${encodeURIComponent(requestedDate)}`
        );
        const data = await readApiResponse(response);
        if (dateInput.value === requestedDate) {
            fillWellbeingForm(data);
            if (status) status.textContent = '';
        }
    } catch (error) {
        if (status) {
            status.textContent = error.message || 'Не удалось загрузить показатели.';
            status.classList.add('error');
        }
    }
}

function initWellbeing() {
    const dateInput = document.getElementById('wellbeingDate');
    const form = document.getElementById('wellbeingForm');
    if (!dateInput || !form || form.dataset.initialized === 'true') return;

    form.dataset.initialized = 'true';
    dateInput.value = getLocalDateInputValue();
    dateInput.addEventListener('change', loadDailyWellbeing);

    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const status = document.getElementById('wellbeingMessage');
        const saveButton = document.getElementById('saveWellbeingBtn');
        const payload = {};

        for (const input of form.querySelectorAll('[name]')) {
            if (input.value === '') continue;
            payload[input.name] = input.type === 'time'
                ? input.value
                : Number(input.value);
        }

        if (Object.keys(payload).length === 0) {
            if (status) {
                status.textContent = 'Заполните хотя бы один показатель.';
                status.classList.add('error');
            }
            return;
        }

        if (saveButton) saveButton.disabled = true;
        if (status) {
            status.textContent = 'Сохранение...';
            status.classList.remove('error');
        }

        try {
            const response = await fetch(
                `${WELLBEING_API_BASE}?date=${encodeURIComponent(dateInput.value)}`,
                {
                    method: 'PUT',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': getCsrfToken(),
                    },
                    body: JSON.stringify(payload),
                }
            );
            const data = await readApiResponse(response);
            fillWellbeingForm(data);
            if (status) {
                status.textContent = 'Показатели сохранены.';
                status.classList.remove('error');
            }
            fetchAICoachAnalysis();
        } catch (error) {
            if (status) {
                status.textContent = error.message || 'Не удалось сохранить показатели.';
                status.classList.add('error');
            }
        } finally {
            if (saveButton) saveButton.disabled = false;
        }
    });

    loadDailyWellbeing();
}

async function fetchGarminMetrics({ updateStatus = true } = {}) {
    const requestId = ++garminRequestId;

    const stepsMetric = document.getElementById('stepsMetric');
    const caloriesTotalEl = document.getElementById('caloriesTotal');
    const caloriesActiveEl = document.getElementById('caloriesActive');
    const caloriesBasalEl = document.getElementById('caloriesBasal');
    const heartRestingEl = document.getElementById('heartResting');
    const heartMinEl = document.getElementById('heartMin');
    const heartMaxEl = document.getElementById('heartMax');
    const stressAverageEl = document.getElementById('stressAverage');
    const sleepHoursEl = document.getElementById('sleepHours');
    const sleepDeepEl = document.getElementById('sleepDeep');
    const sleepLightEl = document.getElementById('sleepLight');
    const sleepRemEl = document.getElementById('sleepRem');
    const sleepAwakeEl = document.getElementById('sleepAwake');
    const lastActivityMetric = document.getElementById('lastActivityMetric');
    const status = document.getElementById('garminStatus');

    const stepsUpdatedAt = document.getElementById('stepsUpdatedAt');
    const caloriesUpdatedAt = document.getElementById('caloriesUpdatedAt');
    const heartRateUpdatedAt = document.getElementById('heartRateUpdatedAt');
    const stressUpdatedAt = document.getElementById('stressUpdatedAt');
    const sleepUpdatedAt = document.getElementById('sleepUpdatedAt');
    const activityUpdatedAt = document.getElementById('activityUpdatedAt');

    if (!currentUser) {
        if (status && updateStatus) {
            status.textContent = 'Войдите, чтобы загрузить показатели Garmin.';
        }
        return;
    }

    // Запрашиваем последние сохранённые данные, без привязки к календарю.
    try {
        const response = await fetch(
            `${GARMIN_API_BASE}/metrics`
        );

        if (!response.ok) {
            throw new Error('Не удалось загрузить показатели Garmin');
        }

        const data = await response.json();

        if (requestId !== garminRequestId) {
            return;
        }

        const daily = data?.daily ?? null;

        // Шаги
        if (stepsMetric) {
            stepsMetric.textContent = formatMetricValue(daily?.steps, 'шагов');
        }

        // Калории
        const calories = daily?.calories ?? null;

        if (caloriesTotalEl) {
            caloriesTotalEl.textContent = formatMetricValue(calories?.total, 'ккал');
        }

        if (caloriesActiveEl) {
            caloriesActiveEl.textContent = formatMetricValue(calories?.active, 'ккал');
        }

        if (caloriesBasalEl) {
            caloriesBasalEl.textContent = formatMetricValue(calories?.basal, 'ккал');
        }

        // Пульс
        const heartRate = daily?.heart_rate ?? null;

        if (heartRestingEl) {
            heartRestingEl.textContent = formatMetricValue(heartRate?.resting, 'уд/мин');
        }

        if (heartMinEl) {
            heartMinEl.textContent = formatMetricValue(heartRate?.minimum, 'уд/мин');
        }

        if (heartMaxEl) {
            heartMaxEl.textContent = formatMetricValue(heartRate?.maximum, 'уд/мин');
        }

        // Стресс
        const stress = daily?.stress ?? null;

        const stressAverageValue =
            stress && typeof stress === 'object'
                ? (stress.average_stress_level ?? stress.average ?? null)
                : (stress ?? null);

        if (stressAverageEl) {
            stressAverageEl.textContent = stressAverageValue == null
                ? 'Нет данных'
                : String(stressAverageValue);
        }

        // Сон
        const sleep = daily?.sleep ?? null;

        // Перевод десятичных часов в часы и минуты.
        const formatSleepDuration = (
            hoursValue,
            { zeroAsDash = false, padMinutes = false } = {}
        ) => {
            if (hoursValue == null || !Number.isFinite(Number(hoursValue))) {
                return 'Нет данных';
            }

            const totalMinutes = Math.round(Number(hoursValue) * 60);

            if (zeroAsDash && totalMinutes === 0) {
                return '--';
            }

            const hours = Math.floor(totalMinutes / 60);
            const minutes = totalMinutes % 60;

            if (hours > 0) {
                const formattedMinutes = padMinutes
                    ? String(minutes).padStart(2, '0')
                    : String(minutes);

                return `${hours} ч ${formattedMinutes} мин`;
            }

            return `${minutes} мин`;
        };

        // Общая продолжительность сна
        if (sleepHoursEl) {
            sleepHoursEl.textContent = formatSleepDuration(
                sleep?.hours,
                { padMinutes: true }
            );
        }

        // Глубокий сон
        if (sleepDeepEl) {
            sleepDeepEl.textContent = formatSleepDuration(sleep?.deep_hours);
        }

        // Лёгкий сон
        if (sleepLightEl) {
            sleepLightEl.textContent = formatSleepDuration(sleep?.light_hours);
        }

        // Быстрый сон (REM)
        if (sleepRemEl) {
            sleepRemEl.textContent = formatSleepDuration(sleep?.rem_hours);
        }

        // Бодрствование
        if (sleepAwakeEl) {
            sleepAwakeEl.textContent = formatSleepDuration(
                sleep?.awake_hours,
                { zeroAsDash: true }
            );
        }

        // Последняя активность
        const activity = data?.last_activity ?? null;

        const activityName = activity?.activityName
            || activity?.activityType?.typeKey
            || 'Нет активности';

        if (lastActivityMetric) {
            lastActivityMetric.textContent = activityName;
            lastActivityMetric.title = activityName;
        }

        // Дата и время начала активности.
        // В базе naive datetime хранится в UTC, поэтому добавляем Z,
        // если часовой пояс явно не указан.
        const activityStartedAt = document.getElementById('activityStartedAt');

        if (activityStartedAt) {
            if (activity?.started_at) {
                const startedAtValue = String(activity.started_at);

                const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(
                    startedAtValue
                );

                const normalizedTimestamp = hasTimezone
                    ? startedAtValue
                    : `${startedAtValue}Z`;

                const startedAt = new Date(normalizedTimestamp);

                activityStartedAt.textContent = Number.isNaN(startedAt.getTime())
                    ? 'Дата и время неизвестны'
                    : new Intl.DateTimeFormat(getInterfaceLocale(), {
                        timeZone: getAccountTimezone(),
                        day: '2-digit',
                        month: '2-digit',
                        year: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                        hourCycle: 'h23',
                    }).format(startedAt);
            } else {
                activityStartedAt.textContent = 'Дата и время неизвестны';
            }
        }

        // Длительность активности
        const activityDuration = document.getElementById('activityDuration');

        if (activityDuration) {
            const seconds = Number(activity?.duration_seconds);

            if (Number.isFinite(seconds) && seconds >= 0) {
                const totalSeconds = Math.floor(seconds);
                const hours = Math.floor(totalSeconds / 3600);
                const minutes = Math.floor((totalSeconds % 3600) / 60);
                const remainingSeconds = totalSeconds % 60;

                const parts = [];

                if (hours > 0) parts.push(`${hours} ч`);
                if (minutes > 0) parts.push(`${minutes} мин`);
                if (remainingSeconds > 0 || parts.length === 0) {
                    parts.push(`${remainingSeconds} сек`);
                }

                activityDuration.textContent = parts.join(' ');
            } else {
                activityDuration.textContent = 'Длительность неизвестна';
            }
        }

        // Дата и время получения данных для каждой карточки.
        const receivedAt = data?.received_at ?? {};

        if (stepsUpdatedAt) {
            stepsUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.steps);
        }

        if (caloriesUpdatedAt) {
            caloriesUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.calories);
        }

        if (heartRateUpdatedAt) {
            heartRateUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.heart_rate);
        }

        if (stressUpdatedAt) {
            stressUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.stress);
        }

        if (sleepUpdatedAt) {
            sleepUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.sleep, 'Сохранено');
        }

        if (activityUpdatedAt) {
            activityUpdatedAt.textContent =
                formatGarminTimestamp(receivedAt.activity);
        }

        // Статус
        if (status && updateStatus) {
            status.textContent = data?.status_message
                || (
                    data?.status === 'success'
                        ? 'Последние данные Garmin Connect загружены'
                        : 'Последние данные Garmin Connect отсутствуют'
                );
        }
    } catch (error) {
        if (requestId !== garminRequestId) {
            return;
        }

        console.error('Error fetching Garmin metrics:', error);

        if (stepsMetric) stepsMetric.textContent = 'Нет данных';
        if (caloriesTotalEl) caloriesTotalEl.textContent = 'Нет данных';
        if (caloriesActiveEl) caloriesActiveEl.textContent = 'Нет данных';
        if (caloriesBasalEl) caloriesBasalEl.textContent = 'Нет данных';
        if (heartRestingEl) heartRestingEl.textContent = 'Нет данных';
        if (heartMinEl) heartMinEl.textContent = 'Нет данных';
        if (heartMaxEl) heartMaxEl.textContent = 'Нет данных';
        if (stressAverageEl) stressAverageEl.textContent = 'Нет данных';
        if (sleepHoursEl) sleepHoursEl.textContent = 'Нет данных';
        if (sleepDeepEl) sleepDeepEl.textContent = 'Нет данных';
        if (sleepLightEl) sleepLightEl.textContent = 'Нет данных';
        if (sleepRemEl) sleepRemEl.textContent = 'Нет данных';
        if (sleepAwakeEl) sleepAwakeEl.textContent = 'Нет данных';

        if (lastActivityMetric) {
            lastActivityMetric.textContent = 'Нет данных';
            lastActivityMetric.title = 'Нет данных';
        }

        const activityStartedAt = document.getElementById('activityStartedAt');
        if (activityStartedAt) {
            activityStartedAt.textContent = 'Дата и время неизвестны';
        }

        const activityDuration = document.getElementById('activityDuration');
        if (activityDuration) {
            activityDuration.textContent = 'Длительность неизвестна';
        }

        [
            stepsUpdatedAt,
            caloriesUpdatedAt,
            heartRateUpdatedAt,
            stressUpdatedAt,
            sleepUpdatedAt,
            activityUpdatedAt,
        ].forEach((element) => {
            if (element) {
                element.textContent = 'Время получения неизвестно';
            }
        });

        if (status && updateStatus) {
            status.textContent = 'Не удалось загрузить последние показатели Garmin Connect.';
        }
    }
}


// Получение данных AI-анализа от FastAPI
async function fetchAICoachAnalysis(forceRefresh = false) {
    const conclusionsEl = document.getElementById('aiConclusionsText');
    const loadAssessmentEl = document.getElementById('aiLoadAssessment');

    if (!currentUser) {
        if (conclusionsEl) {
            conclusionsEl.textContent = 'Войдите, чтобы получить рекомендации AI-коуча.';
        }
        if (loadAssessmentEl) {
            loadAssessmentEl.textContent = 'Требуется авторизация';
        }
        return;
    }

    if (conclusionsEl) {
        conclusionsEl.textContent = 'Анализ тренировочных данных...';
    }

    try {
        const response = await fetch(`${API_BASE}/analyze`, {
            method: 'POST',
            headers: {
                'accept': 'application/json',
                'X-CSRF-Token': getCsrfToken(),
            }
        });

        if (!response.ok) throw new Error('Ошибка при загрузке анализа');

        const data = await response.json();

        if (conclusionsEl) {
            conclusionsEl.textContent = data.ai_conclusions || 'Данные анализа отсутствуют.';
        }
        if (loadAssessmentEl) {
            loadAssessmentEl.textContent = data.load_assessment || 'Нагрузка не определена';
        }
    } catch (error) {
        console.error('Error fetching AI analysis:', error);
        if (conclusionsEl) {
            conclusionsEl.textContent = 'Не удалось загрузить рекомендации AI-коуча.';
        }
    }
}

async function runManualGarminSync() {
    const button = document.getElementById('garminSyncManualBtn');

    if (!button || button.disabled) {
        return;
    }

    if (!currentUser) {
        const status = document.getElementById('garminStatus');
        if (status) {
            status.textContent = 'Войдите, чтобы синхронизировать Garmin.';
        }
        return;
    }

    const label = button.querySelector('span');
    const originalLabel = label?.textContent || 'Синхронизация с Garmin';

    button.disabled = true;

    if (label) {
        label.textContent = 'Синхронизация...';
    }

    const status = document.getElementById('garminStatus');

    if (status) {
        status.textContent = 'Выполняется синхронизация Garmin...';
    }

    try {
        const response = await fetch(
            `${GARMIN_API_BASE}/sync`,
            {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': getCsrfToken(),
                },
            }
        );

        const data = await readJsonResponse(response);

        if (response.status === 409) {
            throw new Error(
                data.detail || 'Синхронизация уже выполняется.'
            );
        }

        if (!response.ok) {
            throw new Error(
                data.detail || 'Не удалось выполнить синхронизацию Garmin.'
            );
        }

        const result = await waitForGarminSync(
            status,
            data.execution_mode
        );

        if (result.status === 'success') {
            if (status) {
                status.textContent = 'Garmin: синхронизация завершена';
            }
        } else if (result.status === 'partial') {
            if (status) {
                status.textContent = 'Garmin: синхронизация завершена частично';
            }
        } else {
            if (status) {
                status.textContent = result.error
                    || 'Garmin: ошибка синхронизации';
            }
        }

        // Перезагружаем показатели из базы данных.
        await fetchGarminMetrics({ updateStatus: false });
        await fetchWorkouts();
        await checkAuthStatus();

    } catch (error) {
        console.error('Manual Garmin sync error:', error);

        if (status) {
            status.textContent = error.message;
        }

    } finally {
        button.disabled = false;

        if (label) {
            label.textContent = originalLabel;
        }
    }
}

async function checkAuthStatus() {
    const userGreetingEl = document.getElementById('userNameGreeting');
    const streakCountEl = document.getElementById('streakCount');
    const authUserSection = document.getElementById('authUserSection');
    const authGuestSection = document.getElementById('authGuestSection');
    const userEmailBadge = document.getElementById('userEmailBadge');

    try {
        const response = await fetch('/api/v1/auth/me', {
            credentials: 'same-origin',
        });
        if (response.ok) {
            const user = await response.json();
            if (user && user.id) {
                currentUser = user;
                window.AppTimeZone = getAccountTimezone();
                selectedDateGlobal = dateInTimezone();
                const timezoneSelect = document.getElementById('profileTimezone');
                if (timezoneSelect) {
                    if (!Array.from(timezoneSelect.options).some(
                        option => option.value === getAccountTimezone()
                    )) {
                        const option = document.createElement('option');
                        option.value = getAccountTimezone();
                        option.textContent = getAccountTimezone();
                        timezoneSelect.appendChild(option);
                    }
                    timezoneSelect.value = getAccountTimezone();
                }
                applyPreferredLanguage(user.preferred_language || 'en');
                setWellbeingAccess(true);

                if (userGreetingEl) {
                    userGreetingEl.textContent = user.full_name || user.email.split('@')[0];
                }
                if (streakCountEl) {
                    const streakDays = Number.isInteger(user.streak_days)
                        ? user.streak_days
                        : 0;
                    const language = user.preferred_language || 'en';
                    const plural = new Intl.PluralRules(
                        language === 'uk' ? 'uk' : language
                    ).select(streakDays);
                    const dayWords = {
                        en: { one: 'day', other: 'days' },
                        ru: { one: 'день', few: 'дня', many: 'дней', other: 'дней' },
                        uk: { one: 'день', few: 'дні', many: 'днів', other: 'днів' },
                    };
                    streakCountEl.textContent =
                        `${streakDays} ${dayWords[language]?.[plural] || dayWords.en.other}`;
                }
                if (userEmailBadge) {
                    userEmailBadge.textContent = user.email;
                }
                const accountEmail = document.getElementById('accountEmail');
                if (accountEmail) accountEmail.textContent = user.email;
                if (authUserSection) authUserSection.style.display = 'flex';
                if (authGuestSection) authGuestSection.style.display = 'none';
                loadDailyWellbeing();
                return user;
            }
        }
    } catch (_) {
        // Оффлайн или тестовое окружение
    }

    currentUser = null;
    setWellbeingAccess(false);
    resetProfileSettingsForUnauthenticatedUser();
    if (userGreetingEl) userGreetingEl.textContent = 'Атлет';
    if (streakCountEl) {
        const zeroStreaks = { en: '0 days', ru: '0 дней', uk: '0 днів' };
        streakCountEl.textContent =
            zeroStreaks[window.AppI18n?.language || 'en'];
    }
    if (authUserSection) authUserSection.style.display = 'none';
    if (authGuestSection) authGuestSection.style.display = 'block';
    return null;
}

function initAuth() {
    const authModal = document.getElementById('authModal');
    const openBtn = document.getElementById('openAuthModalBtn');
    const closeBtn = document.getElementById('closeAuthModal');
    const tabLoginBtn = document.getElementById('tabLoginBtn');
    const tabRegisterBtn = document.getElementById('tabRegisterBtn');
    const loginForm = document.getElementById('loginForm');
    const registerForm = document.getElementById('registerForm');
    const loginError = document.getElementById('loginError');
    const registerError = document.getElementById('registerError');
    const registerLanguage = document.getElementById('registerLanguage');
    const logoutBtn = document.getElementById('logoutBtn');

    if (openBtn && authModal) {
        openBtn.addEventListener('click', () => {
            if (loginError) loginError.style.display = 'none';
            if (registerError) registerError.style.display = 'none';
            authModal.style.display = 'flex';
        });
    }

    if (closeBtn && authModal) {
        closeBtn.addEventListener('click', () => {
            authModal.style.display = 'none';
        });
    }

    if (tabLoginBtn && tabRegisterBtn && loginForm && registerForm) {
        tabLoginBtn.addEventListener('click', () => {
            tabLoginBtn.classList.add('active');
            tabRegisterBtn.classList.remove('active');
            loginForm.style.display = 'flex';
            registerForm.style.display = 'none';
        });

        tabRegisterBtn.addEventListener('click', () => {
            tabRegisterBtn.classList.add('active');
            tabLoginBtn.classList.remove('active');
            registerForm.style.display = 'flex';
            loginForm.style.display = 'none';
        });
    }

    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            if (loginError) loginError.style.display = 'none';

            const email = document.getElementById('loginEmail')?.value.trim();
            const password = document.getElementById('loginPassword')?.value;

            try {
                const res = await fetch('/api/v1/auth/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ email, password }),
                });

                const data = await res.json();
                if (!res.ok) {
                    throw new Error(data.detail || 'Неверный email или пароль.');
                }

                if (authModal) authModal.style.display = 'none';
                loginForm.reset();
                await checkAuthStatus();
                await fetchWorkouts();
                fetchGarminMetrics();
                fetchAICoachAnalysis();
            } catch (err) {
                if (loginError) {
                    loginError.textContent = err.message || 'Ошибка входа.';
                    loginError.style.display = 'block';
                }
            }
        });
    }

    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            if (registerError) registerError.style.display = 'none';

            const fullName = document.getElementById('registerName')?.value.trim() || null;
            const email = document.getElementById('registerEmail')?.value.trim();
            const password = document.getElementById('registerPassword')?.value;
            const preferredLanguage = registerLanguage?.value || 'en';

            try {
                const res = await fetch('/api/v1/auth/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        email,
                        password,
                        full_name: fullName,
                        preferred_language: preferredLanguage,
                    }),
                });

                const data = await res.json();
                if (!res.ok) {
                    throw new Error(data.detail || 'Ошибка регистрации.');
                }

                if (authModal) authModal.style.display = 'none';
                registerForm.reset();
                await checkAuthStatus();
                await fetchWorkouts();
                fetchGarminMetrics();
                fetchAICoachAnalysis();
            } catch (err) {
                if (registerError) {
                    registerError.textContent = err.message || 'Ошибка регистрации.';
                    registerError.style.display = 'block';
                }
            }
        });
    }

    registerLanguage?.addEventListener('change', event => {
        applyPreferredLanguage(event.target.value);
    });

    if (logoutBtn) {
        logoutBtn.addEventListener('click', async () => {
            try {
                await fetch('/api/v1/auth/logout', {
                    method: 'POST',
                    headers: {
                        'X-CSRF-Token': getCsrfToken(),
                    },
                });
            } catch (_) {}

            await checkAuthStatus();
            await fetchWorkouts();
            fetchGarminMetrics();
        });
    }
}

document.addEventListener('DOMContentLoaded', async () => {
    const timezoneSelect = document.getElementById('profileTimezone');
    if (timezoneSelect) {
        const supportedTimezones = typeof Intl.supportedValuesOf === 'function'
            ? Intl.supportedValuesOf('timeZone')
            : [
                'America/Los_Angeles',
                'America/New_York',
                'Asia/Kolkata',
                'Asia/Tokyo',
                'Australia/Sydney',
                'Europe/Berlin',
                'Europe/Kyiv',
                'Europe/London',
                'UTC',
            ];
        const options = new Set([DEFAULT_TIMEZONE, 'UTC', ...supportedTimezones]);
        [...options].sort().forEach(timezone => {
            const option = document.createElement('option');
            option.value = timezone;
            option.textContent = timezone;
            timezoneSelect.appendChild(option);
        });
        timezoneSelect.value = DEFAULT_TIMEZONE;
        timezoneSelect.addEventListener('change', async () => {
            const message = document.getElementById('timezonePreferenceMessage');
            const previousTimezone = getAccountTimezone();
            timezoneSelect.disabled = true;
            if (message) {
                message.textContent = '';
                message.classList.remove('error');
            }
            try {
                const response = await fetch('/api/v1/auth/timezone', {
                    method: 'PUT',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': getCsrfToken(),
                    },
                    body: JSON.stringify({ timezone: timezoneSelect.value }),
                });
                const user = await readApiResponse(response);
                currentUser = { ...currentUser, ...user };
                window.AppTimeZone = user.timezone;
                selectedDateGlobal = dateInTimezone();
                initDate();
                renderCalendar(currentViewMode);
                await fetchWorkouts();
                await fetchGarminMetrics();
                loadDailyWellbeing();
                if (message) {
                    message.textContent = user.preferred_language === 'en'
                        ? 'Time zone preference saved.'
                        : user.preferred_language === 'uk'
                            ? 'Часовий пояс збережено.'
                            : 'Часовой пояс сохранён.';
                }
            } catch (error) {
                timezoneSelect.value = previousTimezone;
                if (message) {
                    message.textContent = error.message || 'Could not save time zone preference.';
                    message.classList.add('error');
                }
            } finally {
                timezoneSelect.disabled = false;
            }
        });
    }
    document.getElementById('profileLanguage')?.addEventListener(
        'change',
        async event => {
            const select = event.target;
            const message = document.getElementById('languagePreferenceMessage');
            select.disabled = true;
            if (message) {
                message.textContent = '';
                message.classList.remove('error');
            }
            try {
                const response = await fetch('/api/v1/auth/language', {
                    method: 'PUT',
                    credentials: 'same-origin',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRF-Token': getCsrfToken(),
                    },
                    body: JSON.stringify({
                        preferred_language: select.value,
                    }),
                });
                const user = await readApiResponse(response);
                currentUser = { ...currentUser, ...user };
                applyPreferredLanguage(user.preferred_language);
                if (message) {
                    message.textContent = user.preferred_language === 'en'
                        ? 'Language preference saved.'
                        : user.preferred_language === 'uk'
                            ? 'Мову інтерфейсу збережено.'
                            : 'Язык интерфейса сохранён.';
                }
            } catch (error) {
                select.value = currentUser?.preferred_language || 'en';
                if (message) {
                    message.textContent = error.message || 'Could not save language preference.';
                    message.classList.add('error');
                }
            } finally {
                select.disabled = false;
            }
        }
    );
    window.addEventListener('app-language-changed', () => {
        syncNativeDateInputLanguage();
        initDate();
        renderCalendar(currentViewMode);
    });
    syncNativeDateInputLanguage();
    initDate();
    initAuth();
    initProfileSettings();
    initAddWorkout();
    await checkAuthStatus();
    initWellbeing();
    await fetchWorkouts();
    fetchGarminMetrics();
    fetchAICoachAnalysis();
    initYearSelector();
    initCalendarViewSwitcher();
    renderCalendar(currentViewMode);

    const runBtn = document.getElementById('runAnalysisBtn');
    if (runBtn) {
        runBtn.addEventListener('click', () => {
            fetchAICoachAnalysis(true);
        });
    }

    const garminSyncBtn = document.getElementById('garminSyncManualBtn');

    if (garminSyncBtn) {
        garminSyncBtn.addEventListener('click', runManualGarminSync);
    }

    const closeModalBtn = document.querySelector('.close-modal');
    if (closeModalBtn) {
        closeModalBtn.addEventListener('click', () => {
            const modal = document.getElementById('dayDetailModal');
            if (modal) {
                modal.style.display = 'none';
            }
        });
    }
});

// --- Блок календаря с поддержкой недели, месяца и года ---

function initYearSelector() {
    const yearSelect = document.getElementById('yearSelector');
    if (!yearSelect) return;

    const currentYear = dateInTimezone().getFullYear();

    yearSelect.innerHTML = '';
    for (let year = currentYear; year >= currentYear - 5; year--) {
        const option = document.createElement('option');
        option.value = year;
        option.textContent = year;
        option.selected = year === selectedDateGlobal.getFullYear();
        yearSelect.appendChild(option);
    }

    yearSelect.addEventListener('change', (event) => {
        

        const selectedYear = parseInt(event.target.value, 10);

        

        if (!Number.isInteger(selectedYear)) {
            return;
        }

        const month = selectedDateGlobal.getMonth();
        const day = selectedDateGlobal.getDate();

        // Определяем последний допустимый день выбранного месяца.
        const daysInMonth = new Date(
            selectedYear,
            month + 1,
            0
        ).getDate();

        selectedDateGlobal = new Date(
            selectedYear,
            month,
            Math.min(day, daysInMonth)
        );

       

        renderCalendar(currentViewMode);
    });
}

function initCalendarViewSwitcher() {
    const switchBtns = document.querySelectorAll('.switch-btn');
    switchBtns.forEach((btn) => {
        btn.addEventListener('click', (e) => {
            switchBtns.forEach((b) => b.classList.remove('active'));
            e.target.classList.add('active');

            currentViewMode = e.target.getAttribute('data-view');
            renderCalendar(currentViewMode);
        });
    });
}

function renderCalendar(mode) {
    const grid = document.getElementById('calendarGrid');
    const titleEl = document.getElementById('calendarPeriodTitle');
    if (!grid || !titleEl) return;

    grid.innerHTML = '';
    grid.className = `calendar-grid mode-${mode}`;

    const now = selectedDateGlobal;

    if (mode === 'week') {
        const weekDates = getWeekDates(now);
        const startDay = weekDates[0].toLocaleDateString(getInterfaceLocale(), { day: 'numeric', month: 'short' });
        const endDay = weekDates[6].toLocaleDateString(getInterfaceLocale(), { day: 'numeric', month: 'short', year: 'numeric' });
        titleEl.textContent = `Неделя: ${startDay} — ${endDay}`;

        renderWeekView(grid, weekDates);
    } else if (mode === 'month') {
        const monthName = now.toLocaleDateString(getInterfaceLocale(), { month: 'long', year: 'numeric' });
        titleEl.textContent = monthName.charAt(0).toUpperCase() + monthName.slice(1);

        renderMonthView(grid, now);
    } else if (mode === 'year') {
        titleEl.textContent = `Год: ${now.getFullYear()}`;

        renderYearView(grid, now);
    }
}

// Вспомогательная функция: получить 7 дней текущей недели
function getWeekDates(currentDate) {
    const d = new Date(currentDate);
    const day = d.getDay();
    const diff = d.getDate() - day + (day === 0 ? -6 : 1);

    const monday = new Date(d.setDate(diff));
    const week = [];

    for (let i = 0; i < 7; i++) {
        const nextDay = new Date(monday);
        nextDay.setDate(monday.getDate() + i);
        week.push(nextDay);
    }
    return week;
}

// 1. Отображение недели (День недели + Число)
function renderWeekView(grid, weekDates) {
    const dayNames = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];

    weekDates.forEach((dateObj, index) => {
        const cell = document.createElement('div');
        cell.className = 'day-cell';

        const dayName = dayNames[index];
        const dayNumber = dateObj.getDate();
        const pickedDate = new Date(dateObj.getFullYear(), dateObj.getMonth(), dateObj.getDate());
        const workoutCount = getWorkoutsForDate(pickedDate).length;
        if (workoutCount > 0) cell.classList.add('workout-active');

        cell.innerHTML = `
            <span style="font-size: 0.7rem; color: var(--text-secondary);">${dayName}</span>
            <strong style="font-size: 1rem; margin-top: 2px;">${dayNumber}</strong>
        `;
        if (workoutCount > 0) {
            const count = document.createElement('span');
            count.className = 'workout-count';
            count.textContent = String(workoutCount);
            cell.appendChild(count);
        }
        cell.addEventListener('click', () => {
            selectedDateGlobal = pickedDate;
            showDayDetails(pickedDate);
        });
        grid.appendChild(cell);
    });
}

// 2. Отображение месяца (Шапка дней недели + Числа с правильным смещением)
function renderMonthView(grid, currentDate) {
    const year = currentDate.getFullYear();
    const month = currentDate.getMonth();

    const monthName = currentDate.toLocaleDateString(getInterfaceLocale(), { month: 'long', year: 'numeric' });
    const titleEl = document.getElementById('calendarPeriodTitle');
    if (titleEl) {
        titleEl.textContent = monthName.charAt(0).toUpperCase() + monthName.slice(1);
    }

    const weekDays = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'];
    weekDays.forEach((day) => {
        const headerCell = document.createElement('div');
        headerCell.className = 'weekday-header';
        headerCell.textContent = day;
        grid.appendChild(headerCell);
    });

    const firstDayIndex = new Date(year, month, 1).getDay();
    const startingEmptyCells = firstDayIndex === 0 ? 6 : firstDayIndex - 1;

    for (let i = 0; i < startingEmptyCells; i++) {
        const emptyCell = document.createElement('div');
        emptyCell.className = 'day-cell empty';
        grid.appendChild(emptyCell);
    }

    const daysInMonth = new Date(year, month + 1, 0).getDate();

    for (let day = 1; day <= daysInMonth; day++) {
        const cell = document.createElement('div');
        cell.className = 'day-cell';
        const pickedDate = new Date(year, month, day);
        const workoutCount = getWorkoutsForDate(pickedDate).length;
        if (workoutCount > 0) cell.classList.add('workout-active');

        cell.innerHTML = `<strong style="font-size: 0.85rem;">${day}</strong>`;
        if (workoutCount > 0) {
            const count = document.createElement('span');
            count.className = 'workout-count';
            count.textContent = String(workoutCount);
            cell.appendChild(count);
        }
        cell.addEventListener('click', () => {
            selectedDateGlobal = pickedDate;
            showDayDetails(pickedDate);
        });
        grid.appendChild(cell);
    }
}

// 3. Отображение года (12 месяцев)
function renderYearView(grid, currentDate) {
    const months = ['Янв', 'Фев', 'Мар', 'Апр', 'Май', 'Июн', 'Июл', 'Авг', 'Сен', 'Окт', 'Ноя', 'Дек'];

    months.forEach((monthName, index) => {
        const cell = document.createElement('div');
        cell.className = 'day-cell month-cell';

        const monthCount = activityWorkouts.filter(workout => {
            const dateKey = getWorkoutDateKey(workout);
            if (!dateKey) return false;
            const date = new Date(`${dateKey}T00:00:00`);
            return date.getFullYear() === currentDate.getFullYear()
                && date.getMonth() === index;
        }).length;
        if (monthCount > 0) cell.classList.add('workout-active');

        cell.innerHTML = `<span style="font-size: 0.85rem; font-weight: 600;">${monthName}</span>`;
        if (monthCount > 0) {
            const count = document.createElement('span');
            count.className = 'workout-count';
            count.textContent = String(monthCount);
            cell.appendChild(count);
        }
        cell.addEventListener('click', () => {
            currentViewMode = 'month';
            selectedDateGlobal = new Date(currentDate.getFullYear(), index, 1);

            document.querySelectorAll('.switch-btn').forEach((b) => {
                b.classList.toggle('active', b.getAttribute('data-view') === 'month');
            });
            renderCalendar('month');
        });
        grid.appendChild(cell);
    });
}

function showDayDetails(date) {
    const modal = document.getElementById('dayDetailModal');
    const titleEl = document.getElementById('modalDateTitle');
    const listEl = document.getElementById('modalActivitiesList');
    if (titleEl) {
        titleEl.textContent = `Активность: ${date.toLocaleDateString(getInterfaceLocale(), {
            weekday: 'long',
            day: 'numeric',
            month: 'long',
            year: 'numeric',
        })}`;
    }
    if (listEl) {
        listEl.replaceChildren();
        showWorkoutEntries(listEl, date);
    }
    if (modal) modal.style.display = 'flex';
}