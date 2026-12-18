
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const APP_PATH = new URL('../static/app.js', import.meta.url);
const APP_SOURCE = readFileSync(APP_PATH, 'utf8');
const INDEX_PATH = new URL('../static/index.html', import.meta.url);
const INDEX_SOURCE = readFileSync(INDEX_PATH, 'utf8');

const html = `
<!DOCTYPE html>
<html>
<body>
    <input id="nativeDateInput" type="date">
    <input id="nativeDateTimeInput" type="datetime-local">
    <div id="currentDate"></div>

    <div id="stepsMetric"></div>
    <div id="caloriesTotal"></div>
    <div id="caloriesActive"></div>
    <div id="caloriesBasal"></div>

    <div id="heartResting"></div>
    <div id="heartMin"></div>
    <div id="heartMax"></div>

    <div id="stressAverage"></div>

    <div id="sleepHours"></div>
    <div id="sleepDeep"></div>
    <div id="sleepLight"></div>
    <div id="sleepRem"></div>
    <div id="sleepAwake"></div>

    <div id="lastActivityMetric"></div>
    <div id="activityStartedAt"></div>
    <div id="activityDuration"></div>
    <div id="garminStatus"></div>
    <button id="garminSyncManualBtn">
        <span>Синхронизация с Garmin</span>
    </button>

    <div id="aiConclusionsText"></div>
    <div id="aiLoadAssessment"></div>
    <button id="runAnalysisBtn"></button>

    <select id="yearSelector"></select>

    <button class="switch-btn active" data-view="week"></button>
    <button class="switch-btn" data-view="month"></button>
    <button class="switch-btn" data-view="year"></button>

    <div id="calendarGrid"></div>
    <div id="calendarPeriodTitle"></div>
    <p id="activityDiaryStatus"></p>

    <button id="profileSettingsBtn" type="button">Профиль и цели</button>
    <div id="authModal"></div>
    <div id="loginError" style="display:none"></div>
    <button id="addWorkoutBtn" type="button">Добавить тренировку</button>
    <div id="addWorkoutModal" style="display:none">
        <button id="closeAddWorkoutModal"></button>
        <form id="addWorkoutForm">
            <input id="workoutTitle">
            <select id="workoutType">
                <option value=""></option>
                <option value="running">Running</option>
            </select>
            <select id="workoutStatus">
                <option value="completed">Completed</option>
                <option value="planned">Planned</option>
            </select>
            <input id="workoutStartedAt">
            <input id="workoutDuration">
            <input id="workoutDistance">
            <input id="workoutCalories">
            <input id="workoutAvgHeartRate">
            <input id="workoutMaxHeartRate">
            <input id="workoutPerceivedExertion">
            <textarea id="workoutNotes"></textarea>
            <button id="saveWorkoutBtn"></button>
        </form>
        <p id="addWorkoutMessage"></p>
    </div>
    <div id="profileSettingsModal" style="display:none">
        <button id="closeProfileSettingsModal"></button>
        <button data-profile-tab="profile" id="profileTabButton"></button>
        <button data-profile-tab="connections" id="connectionsTabButton"></button>
        <div id="profileTabPanel"></div>
        <div id="connectionsTabPanel" hidden></div>
        <p id="accountEmail"></p>
        <select id="profileTimezone"></select>
        <p id="timezonePreferenceMessage"></p>
        <form id="accountPasswordForm">
            <input id="accountCurrentPassword">
            <input id="accountNewPassword">
            <button id="changeAccountPasswordBtn"></button>
        </form>
        <p id="accountPasswordMessage"></p>
        <input id="accountDeletePassword">
        <button id="deleteAccountBtn"></button>
        <p id="accountDeleteMessage"></p>
        <form id="athleteProfileForm">
            <input id="profileDateOfBirth">
            <input id="profileAge">
            <select id="profileSex"></select>
            <input id="profileAgeGroup">
            <input id="profileHeight">
            <input id="profileWeight">
            <input id="profileMainSport">
            <input id="profileSportYears">
            <input id="profileWeeklyTrainingFrequency">
            <input id="profileCompetitionExperience">
            <input id="profileOtherSports">
            <select id="profileTrainingLevel">
                <option value="">Выберите уровень</option>
                <option value="Начальный">Начальный</option>
                <option value="Любительский">Любительский</option>
                <option value="Средний">Средний</option>
                <option value="Продвинутый">Продвинутый</option>
                <option value="Соревновательный">Соревновательный</option>
                <option value="Профессиональный">Профессиональный</option>
                <option value="__custom__">Указать свой вариант</option>
            </select>
            <input id="profileTrainingLevelCustom" hidden>
            <div id="weightHistoryList"></div>
            <button id="addWeightMeasurementBtn" type="button"></button>
            <div id="weightHistoryChart"></div>

            <input id="profileVo2Max">
            <input id="profileRestingHeartRate">
            <input id="profileMaxHeartRate">
            <input id="profileThresholdHeartRate">
            <input id="profileThresholdPace">
            <input id="profileBodyFat">

            <input id="profilePrimaryGoal">

            <input id="profileGoalEvent">
            <input id="profileGoalDate">
            <input id="profileGoalDistance">
            <input id="profileGoalResult">
            <textarea id="profileGoalMilestones"></textarea>
            <input id="profilePreferredDays">
            <input id="profilePreferredTime">
            <input id="profilePreferredDuration">
            <input id="profileFavoriteWorkouts">
            <input id="profileUnavailableDays">
            <input id="profileMaxWeeklySessions">
            <input id="profileMaxSessionDuration">
            <input id="profileAvailableEquipment">
            <textarea id="profileOtherConstraints"></textarea>
            <input id="profileAverageSleep">
            <input id="profileStressLevel">
            <textarea id="profileHealthLimitations"></textarea>
            <textarea id="profilePostWorkoutFeeling"></textarea>
            <textarea id="profileRecoveryNotes"></textarea>

            <button id="saveAthleteProfileBtn"></button>
        </form>
        <p id="profileFormMessage"></p>
        <p id="geminiCredentialStatus"></p>
        <form id="geminiCredentialForm">
            <input id="geminiApiKey">
            <button id="saveGeminiCredentialBtn"></button>
        </form>
        <button id="deleteGeminiCredentialBtn"></button>
        <p id="geminiCredentialMessage"></p>
        <p id="garminCredentialStatus"></p>
        <form id="garminCredentialForm">
            <input id="garminEmail">
            <input id="garminPassword">
            <button id="saveGarminCredentialBtn"></button>
        </form>
        <button id="deleteGarminCredentialBtn"></button>
        <p id="garminCredentialMessage"></p>
    </div>

    <div id="dayDetailModal" style="display:none">
        <div id="modalDateTitle"></div>
        <div id="modalActivitiesList"></div>
    </div>
</body>
</html>
`;

function jsonResponse(data) {
    return {
        ok: true,
        json: async () => data
    };
}

function deferred() {
    let resolve;

    const promise = new Promise((res) => {
        resolve = res;
    });

    return { promise, resolve };
}

async function createApp(initialDate = null, url = 'http://localhost') {
    const dom = new JSDOM(html, {
        runScripts: 'outside-only',
        url
    });

    const { window } = dom;
    const calls = [];

    window.console.error = () => {};

    window.fetch = async (url) => {
        calls.push(String(url));

        if (String(url).includes('/metrics')) {
            return jsonResponse({});
        }

        return jsonResponse({});
    };

    const ready = new Promise((resolve) => {
        window.document.addEventListener(
            'DOMContentLoaded',
            resolve,
            { once: true }
        );
    });

    let appSource = APP_SOURCE;

    if (initialDate) {
        const year = initialDate.getFullYear();
        const month = initialDate.getMonth();
        const day = initialDate.getDate();

        appSource = appSource.replace(
            'let selectedDateGlobal = new Date();',
            `let selectedDateGlobal = new Date(${year}, ${month}, ${day});`
        );
    }

    appSource += `
        window.__getSelectedDateForTest = () => selectedDateGlobal;
        window.__setCurrentUserForTest = (user) => { currentUser = user; };
        window.__fetchWorkoutsForTest = fetchWorkouts;
        window.__renderCalendarForTest = renderCalendar;
    `;
    window.eval(appSource);

    const closeButton = window.document.createElement('button');
    closeButton.className = 'close-modal';
    window.document.body.appendChild(closeButton);

    await ready;
    await new Promise(resolve => setTimeout(resolve, 0));

    return { dom, window, calls, closeButton };
}

function getText(window, id) {
    return window.document.getElementById(id).textContent;
}

test('язык интерфейса обновляет язык нативных полей даты и времени', async () => {
    const { window } = await createApp();
    const dateInput = window.document.getElementById('nativeDateInput');
    const dateTimeInput = window.document.getElementById('nativeDateTimeInput');

    assert.equal(dateInput.lang, 'en');
    assert.equal(dateTimeInput.lang, 'en');

    window.document.documentElement.lang = 'uk';
    window.dispatchEvent(new window.Event('app-language-changed'));

    assert.equal(dateInput.lang, 'uk');
    assert.equal(dateTimeInput.lang, 'uk');

    window.close();
});

test('API получает последние данные Garmin без client-side user_id', async () => {
    const { window, calls } = await createApp();

    calls.length = 0;
    window.__setCurrentUserForTest({ id: 7 });

    await window.fetchGarminMetrics();

    const request = calls.find(url => url.includes('/metrics'));

    assert.ok(request, 'Запрос /metrics должен выполняться');

    const url = new URL(request, 'http://localhost');

    assert.equal(url.pathname, '/api/v1/garmin/metrics');
    assert.equal(url.search, '');
    assert.equal(
        url.searchParams.has('target_date'),
        false,
        'Запрос Garmin не должен зависеть от выбранной даты'
    );

    window.close();
});

test('Кнопка добавления создаёт ручную тренировку с CSRF и корректными единицами', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=workout-csrf; path=/';
    window.__setCurrentUserForTest({
        id: 7,
        timezone: 'America/Los_Angeles'
    });

    let request;
    window.fetch = async (url, options = {}) => {
        if (String(url) === '/api/v1/workouts') {
            request = { url: String(url), options };
            return {
                ok: true,
                status: 201,
                json: async () => ({ id: 12, owner_id: 7 })
            };
        }
        return jsonResponse({});
    };

    window.document.getElementById('addWorkoutBtn').click();
    assert.equal(
        window.document.getElementById('addWorkoutModal').style.display,
        'flex'
    );
    window.document.getElementById('workoutTitle').value = 'Вечерний бег';
    window.document.getElementById('workoutType').value = 'running';
    window.document.getElementById('workoutStatus').value = 'completed';
    window.document.getElementById('workoutStartedAt').value = '2026-11-25T18:30';
    window.document.getElementById('workoutDuration').value = '45';
    window.document.getElementById('workoutDistance').value = '7.25';
    window.document.getElementById('workoutCalories').value = '430';
    window.document.getElementById('workoutAvgHeartRate').value = '142';
    window.document.getElementById('workoutMaxHeartRate').value = '174';
    window.document.getElementById('workoutPerceivedExertion').value = '6.5';
    window.document.getElementById('workoutNotes').value = 'Лёгкий темп';
    window.document.getElementById('addWorkoutForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(request.url, '/api/v1/workouts');
    assert.equal(request.options.method, 'POST');
    assert.equal(request.options.headers['X-CSRF-Token'], 'workout-csrf');
    const payload = JSON.parse(request.options.body);
    assert.equal(payload.title, 'Вечерний бег');
    assert.equal(payload.training_type, 'running');
    assert.equal(payload.status, 'completed');
    assert.equal(payload.duration_seconds, 2700);
    assert.equal(payload.distance_meters, 7250);
    assert.equal(payload.calories, 430);
    assert.equal(payload.avg_heart_rate, 142);
    assert.equal(payload.max_heart_rate, 174);
    assert.equal(payload.perceived_exertion, 6.5);
    assert.equal(payload.notes, 'Лёгкий темп');
    assert.equal(payload.started_at, '2026-11-26T02:30:00.000Z');
    assert.equal(
        window.document.getElementById('addWorkoutMessage').textContent,
        'Тренировка сохранена.'
    );
    assert.equal(
        window.document.getElementById('workoutTitle').value,
        ''
    );

    window.close();
});

test('Дневник показывает ручные и Garmin-тренировки в фактические даты', async () => {
    const { window } = await createApp(new Date(2026, 10, 30));
    window.__setCurrentUserForTest({
        id: 7,
        timezone: 'America/Los_Angeles'
    });
    const requests = [];
    window.fetch = async (url, options = {}) => {
        requests.push({ url: String(url), options });
        if (String(url).startsWith('/api/v1/workouts?')) {
            return jsonResponse([
                {
                    id: 1,
                    title: 'Ручная тренировка',
                    started_at: '2026-12-01T01:00:00Z',
                    scheduled_time: '2026-12-01T01:00:00Z',
                    status: 'completed',
                    training_type: 'running',
                    duration_seconds: 1800,
                    distance_meters: 5000,
                    external_id: null,
                },
                {
                    id: 2,
                    title: 'Тренировка Garmin',
                    started_at: '2026-12-01T02:00:00Z',
                    scheduled_time: '2026-12-01T02:00:00Z',
                    status: 'completed',
                    external_id: 'garmin-activity-2',
                },
            ]);
        }
        return jsonResponse({});
    };

    await window.__fetchWorkoutsForTest();
    window.__renderCalendarForTest('month');

    const workoutDay = [...window.document.querySelectorAll('#calendarGrid .day-cell')]
        .find(cell => cell.querySelector('strong')?.textContent === '30');
    assert.ok(workoutDay);
    assert.ok(workoutDay.classList.contains('workout-active'));
    assert.equal(workoutDay.querySelector('.workout-count')?.textContent, '2');
    assert.equal(requests[0].url, '/api/v1/workouts?limit=200&offset=0');

    workoutDay.click();
    const modal = window.document.getElementById('modalActivitiesList');
    assert.match(modal.textContent, /Ручная тренировка/);
    assert.match(modal.textContent, /Тренировка Garmin/);
    assert.match(modal.textContent, /Добавлено вручную/);
    assert.match(modal.textContent, /Garmin/);
    assert.match(modal.textContent, /5\.00 км/);
    const detailLinks = [...modal.querySelectorAll('.activity-entry-details-link')];
    assert.equal(detailLinks.length, 2);
    assert.equal(
        detailLinks[0].getAttribute('href'),
        '/activity.html?workout_id=1'
    );
    assert.equal(
        detailLinks[1].getAttribute('href'),
        '/activity.html?workout_id=2'
    );

    window.close();
});

test('Часовой пояс аккаунта сохраняется и обновляет дневник', async () => {
    const { window, calls } = await createApp();
    window.document.cookie = 'csrf_token=timezone-csrf; path=/';
    window.__setCurrentUserForTest({
        id: 7,
        timezone: 'Europe/Kyiv',
        preferred_language: 'en'
    });
    window.fetch = async (url, options = {}) => {
        calls.push({ url: String(url), options });
        if (String(url) === '/api/v1/auth/timezone') {
            return jsonResponse({
                id: 7,
                timezone: 'America/Los_Angeles',
                preferred_language: 'en'
            });
        }
        if (String(url).startsWith('/api/v1/workouts?')) {
            return jsonResponse([]);
        }
        return jsonResponse({});
    };

    const selector = window.document.getElementById('profileTimezone');
    selector.value = 'America/Los_Angeles';
    selector.dispatchEvent(new window.Event('change', { bubbles: true }));
    await new Promise(resolve => setTimeout(resolve, 0));

    const update = calls.find(call => call.url === '/api/v1/auth/timezone');
    assert.ok(update);
    assert.equal(update.options.method, 'PUT');
    assert.equal(update.options.headers['X-CSRF-Token'], 'timezone-csrf');
    assert.deepEqual(
        JSON.parse(update.options.body),
        { timezone: 'America/Los_Angeles' }
    );
    assert.equal(window.AppTimeZone, 'America/Los_Angeles');
    assert.equal(
        window.document.getElementById('timezonePreferenceMessage').textContent,
        'Time zone preference saved.'
    );

    window.close();
});

test('Окно профиля загружает профиль и только статусы подключений', async () => {
    const { window, calls } = await createApp();
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async url => {
        calls.push(String(url));
        if (String(url).endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (String(url).endsWith('/ai-coach/profile')) {
            return jsonResponse({
                date_of_birth: '1990-05-15',
                age: 36,
                sex: 'female',
                height_cm: 168,
                weight_kg: 62,
                sports_experience: {
                    main_sport: 'Бокс',
                    level: 'Продвинутый',
                    years: 5,
                    weekly_frequency: 4
                },
                performance_metrics: {
                    vo2max: 45,
                    resting_heart_rate: 52,
                    custom_fields: [
                        {
                            id: 'metric_1',
                            label: 'Пороговый пульс',
                            value: 165,
                            type: 'number',
                            unit: 'уд/мин'
                        }
                    ],
                    weight_history: [
                        {
                            id: 'weight_1',
                            date: '2026-11-20',
                            value_kg: 62
                        }
                    ]
                },
                training_goals: {
                    primary: 'Выносливость',
                    event: 'Полумарафон',
                    target_date: '2026-09-10',
                    milestones: ['10 км', '15 км']
                },
                preferences: {
                    preferred_days: ['пн', 'ср'],
                    preferred_duration_minutes: 60
                },
                schedule_constraints: {
                    unavailable_days: ['вт'],
                    max_weekly_sessions: 5
                },
                recovery_profile: {
                    average_sleep_hours: 8,
                    stress_level: 3
                }
            });
        }
        if (String(url).endsWith('/user-credentials/gemini')) {
            return jsonResponse({ provider: 'gemini', configured: true });
        }
        if (String(url).endsWith('/garmin/credentials')) {
            return jsonResponse({
                provider: 'garmin',
                configured: false,
                status: 'disconnected'
            });
        }
        return jsonResponse({});
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(
        window.document.getElementById('profileSettingsModal').style.display,
        'flex'
    );
    assert.equal(window.document.getElementById('profileDateOfBirth').value, '1990-05-15');
    assert.equal(window.document.getElementById('profileAge').value, '36');
    assert.equal(window.document.getElementById('profileMainSport').value, 'Бокс');
    assert.equal(window.document.getElementById('profilePrimaryGoal').value, 'Выносливость');
    assert.equal(window.document.getElementById('profileVo2Max').value, '45');
    assert.equal(window.document.getElementById('profileRestingHeartRate').value, '52');
    assert.equal(window.document.getElementById('profileGoalEvent').value, 'Полумарафон');
    assert.equal(window.document.getElementById('profileGoalMilestones').value, '10 км, 15 км');
    assert.equal(window.document.getElementById('profilePreferredDays').value, 'пн, ср');
    assert.equal(window.document.getElementById('profileUnavailableDays').value, 'вт');
    assert.equal(window.document.getElementById('profileAverageSleep').value, '8');

    assert.equal(window.document.getElementById('profileSportYears').value, '5');
    assert.equal(
        window.document.getElementById('profileWeeklyTrainingFrequency').value,
        '4'
    );
    assert.match(
        window.document.getElementById('weightHistoryList').textContent,
        /2026-11-20: 62 кг/
    );
    assert.ok(
        window.document.getElementById('weightHistoryChart').querySelector('svg'),
        'История веса должна отображаться на SVG-графике'
    );

    assert.equal(window.document.getElementById('geminiCredentialStatus').textContent, 'Учётные данные сохранены');
    assert.equal(window.document.getElementById('garminCredentialStatus').textContent, 'Не настроено');
    assert.equal(window.document.getElementById('deleteGeminiCredentialBtn').disabled, false);
    assert.equal(window.document.getElementById('deleteGarminCredentialBtn').disabled, true);
    assert.ok(calls.includes('/api/v1/user-credentials/gemini'));
    assert.ok(calls.includes('/api/v1/garmin/credentials'));
    assert.ok(calls.includes('/api/v1/ai-coach/profile'));

    window.document.getElementById('connectionsTabButton').click();
    assert.equal(window.document.getElementById('profileTabPanel').hidden, true);
    assert.equal(window.document.getElementById('connectionsTabPanel').hidden, false);

    window.close();
});

test('Окно профиля повторно проверяет сессию и не запрашивает данные при истёкшей авторизации', async () => {
    const { window, calls } = await createApp();
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async url => {
        calls.push(String(url));
        if (String(url).endsWith('/auth/me')) {
            return {
                ok: false,
                status: 401,
                json: async () => ({ detail: 'Требуется авторизация.' })
            };
        }
        return jsonResponse({});
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(window.document.getElementById('profileSettingsModal').style.display, 'none');
    assert.equal(window.document.getElementById('authModal').style.display, 'flex');
    assert.match(
        window.document.getElementById('loginError').textContent,
        /Войдите, чтобы управлять профилем/
    );
    assert.equal(calls.some(url => url.endsWith('/garmin/credentials')), false);
    assert.equal(calls.some(url => url.endsWith('/ai-coach/profile')), false);

    window.close();
});

test('Ответ 401 при сохранении профиля открывает вход и сообщает об истёкшей сессии', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async (url, options = {}) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (target.endsWith('/ai-coach/profile') && options.method === 'POST') {
            return {
                ok: false,
                status: 401,
                json: async () => ({ detail: 'Требуется авторизация.' })
            };
        }
        if (target.endsWith('/ai-coach/profile')) return jsonResponse({});
        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(window.document.getElementById('authModal').style.display, 'flex');
    assert.match(
        window.document.getElementById('loginError').textContent,
        /Сессия истекла/
    );

    window.close();
});

test('Профиль сохраняет фиксированные поля, историю веса и неизвестные ключи с CSRF', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });

    const initialProfile = {
        date_of_birth: '1990-05-15',
        age: 36,
        sex: 'female',
        height_cm: 168,
        weight_kg: 62,
        sports_experience: {
            years: 5,
            main_sport: 'Бокс',
            level: 'Средний',
            legacy_sport_key: 'preserve-me'
        },
        performance_metrics: {
            vo2max: 48,
            legacy_metric: {
                source: 'old-import',
                value: 'preserve-me'
            },
            weight_history: [
                {
                    id: 'weight_existing',
                    date: '2026-11-20',
                    value_kg: 62,
                    source: 'garmin'
                }
            ],
            custom_fields: [
                {
                    id: 'metric_existing',
                    label: 'Пороговый пульс',
                    value: 165,
                    type: 'number',
                    unit: 'уд/мин',
                    source_metadata: 'preserve-me'
                }
            ]
        },
        training_goals: {
            primary: 'Выносливость',
            legacy_goal_key: 'preserve-me'
        },
        preferences: {
            frequency: 4,
            unknown_preference: 'preserve-me'
        },
        schedule_constraints: {
            days: ['пн', 'ср'],
            unknown_schedule_key: 'preserve-me'
        },
        recovery_profile: {
            sleep_hours: 8,
            unknown_recovery_key: 'preserve-me'
        }
    };

    let request;

    window.fetch = async (url, options = {}) => {
        const target = String(url);

        if (target.endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }

        if (target.endsWith('/ai-coach/profile') && options.method === 'POST') {
            request = { url: target, options };
            return jsonResponse(JSON.parse(options.body));
        }

        if (target.endsWith('/ai-coach/profile')) {
            return jsonResponse(initialProfile);
        }

        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    window.document.getElementById('profileDateOfBirth').value = '1990-05-15';
    window.document.getElementById('profileMainSport').value = 'Бокс';
    window.document.getElementById('profileTrainingLevel').value = 'Средний';
    window.document.getElementById('profilePrimaryGoal').value = 'Подготовка к соревнованиям';
    window.document.getElementById('profileVo2Max').value = '52';
    window.document.getElementById('profileThresholdHeartRate').value = '165';
    window.document.getElementById('profileGoalEvent').value = 'Осенний полумарафон';
    window.document.getElementById('profileGoalDate').value = '2026-10-10';
    window.document.getElementById('profileGoalDistance').value = '21.1';
    window.document.getElementById('profileGoalMilestones').value = '10 км\n15 км';
    window.document.getElementById('profilePreferredDays').value = 'пн, ср, сб';
    window.document.getElementById('profilePreferredDuration').value = '75';
    window.document.getElementById('profileUnavailableDays').value = 'вт';
    window.document.getElementById('profileMaxWeeklySessions').value = '5';
    window.document.getElementById('profileAvailableEquipment').value = 'гантели, коврик';
    window.document.getElementById('profileAverageSleep').value = '7.5';
    window.document.getElementById('profileStressLevel').value = '3';
    window.document.getElementById('profileHealthLimitations').value = 'Без прыжков';

    // Добавляем новое измерение веса через интерфейс.
    window.document.getElementById('addWeightMeasurementBtn').click();

    const weightEditor = window.document.querySelector('[data-weight-editor]');
    assert.ok(weightEditor, 'Должен открыться редактор измерения веса');

    weightEditor.querySelector('[data-profile-editor-property="weight-date"]').value = '2026-11-27';
    weightEditor.querySelector('[data-profile-editor-property="weight-value"]').value = '61.5';
    weightEditor.querySelector('[data-weight-action="save"]').click();

    assert.match(
        window.document.getElementById('weightHistoryList').textContent,
        /2026-11-27: 61.5 кг/
    );

    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.ok(request, 'Должен отправиться POST профиля');
    assert.equal(request.url, '/api/v1/ai-coach/profile');
    assert.equal(request.options.method, 'POST');
    assert.equal(request.options.headers['X-CSRF-Token'], 'profile-csrf');

    const payload = JSON.parse(request.options.body);

    assert.equal(payload.date_of_birth, '1990-05-15');
    assert.equal(payload.sports_experience.main_sport, 'Бокс');
    assert.equal(payload.sports_experience.level, 'Средний');
    assert.equal(payload.sports_experience.legacy_sport_key, 'preserve-me');

    assert.deepEqual(payload.performance_metrics.legacy_metric, {
        source: 'old-import',
        value: 'preserve-me'
    });

    const existingMetric = payload.performance_metrics.custom_fields.find(
        field => field.id === 'metric_existing'
    );
    assert.equal(
        existingMetric.source_metadata,
        'preserve-me',
        'Старые пользовательские поля должны сохраняться'
    );
    assert.equal(payload.performance_metrics.vo2max, 52);
    assert.equal(payload.performance_metrics.threshold_heart_rate, 165);

    assert.equal(payload.performance_metrics.weight_history.length, 2);
    assert.equal(payload.performance_metrics.weight_history[0].source, 'garmin');
    assert.equal(payload.weight_kg, 61.5);

    assert.equal(
        payload.training_goals.primary,
        'Подготовка к соревнованиям'
    );
    assert.equal(payload.training_goals.event, 'Осенний полумарафон');
    assert.equal(payload.training_goals.target_date, '2026-10-10');
    assert.equal(payload.training_goals.target_distance_km, 21.1);
    assert.deepEqual(payload.training_goals.milestones, ['10 км', '15 км']);
    assert.equal(payload.training_goals.legacy_goal_key, 'preserve-me');
    assert.deepEqual(payload.preferences.preferred_days, ['пн', 'ср', 'сб']);
    assert.equal(payload.preferences.preferred_duration_minutes, 75);
    assert.equal(payload.preferences.unknown_preference, 'preserve-me');
    assert.deepEqual(payload.schedule_constraints.unavailable_days, ['вт']);
    assert.equal(payload.schedule_constraints.max_weekly_sessions, 5);
    assert.deepEqual(payload.schedule_constraints.available_equipment, ['гантели', 'коврик']);
    assert.equal(payload.schedule_constraints.unknown_schedule_key, 'preserve-me');
    assert.equal(payload.recovery_profile.average_sleep_hours, 7.5);
    assert.equal(payload.recovery_profile.stress_level, 3);
    assert.equal(payload.recovery_profile.health_limitations, 'Без прыжков');
    assert.equal(payload.recovery_profile.unknown_recovery_key, 'preserve-me');

    assert.equal(
        window.document.getElementById('profileFormMessage').textContent,
        'Профиль сохранён.'
    );

    window.close();
});

test('Профиль сохраняется, даже если пользователь оставил разделы незаполненными', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });

    let savedPayload;
    window.fetch = async (url, options = {}) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (target.endsWith('/ai-coach/profile') && options.method === 'POST') {
            savedPayload = JSON.parse(options.body);
            return jsonResponse(savedPayload);
        }
        if (target.endsWith('/ai-coach/profile')) {
            return jsonResponse({});
        }
        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    const trainingLevel = window.document.getElementById('profileTrainingLevel');
    trainingLevel.value = '__custom__';
    trainingLevel.dispatchEvent(new window.Event('change', { bubbles: true }));
    assert.equal(
        window.document.getElementById('profileTrainingLevelCustom').required,
        false,
        'Свой уровень подготовки можно указать позже'
    );
        window.document.getElementById('addWeightMeasurementBtn').click();
        assert.equal(
            window.document.getElementById('athleteProfileForm').checkValidity(),
            true,
            'Пустые поля и незавершённое измерение веса не должны блокировать отправку профиля'
        );

    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.ok(savedPayload, 'Пустой профиль должен сохраняться');
    for (const section of [
        'sports_experience',
        'training_goals',
        'performance_metrics',
        'preferences',
        'schedule_constraints',
        'recovery_profile'
    ]) {
        assert.equal(savedPayload[section], null, `${section} остаётся необязательным`);
    }
    assert.equal(savedPayload.date_of_birth, null);
    assert.equal(savedPayload.sex, null);
    assert.equal(savedPayload.height_cm, null);
    assert.equal(savedPayload.weight_kg, null);
    assert.equal(
        window.document.getElementById('profileFormMessage').textContent,
        'Профиль сохранён.'
    );

    window.close();
});

test('Постоянные поля профиля не требуют добавления и позволяют заполнить все разделы', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });

    let savedPayload;
    window.fetch = async (url, options = {}) => {
        if (String(url).endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (String(url).endsWith('/ai-coach/profile') && options.method === 'POST') {
            savedPayload = JSON.parse(options.body);
            return jsonResponse(savedPayload);
        }
        if (String(url).endsWith('/ai-coach/profile')) {
            return jsonResponse({});
        }
        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(
        window.document.querySelectorAll('[data-add-profile-field]').length,
        0,
        'В фиксированных разделах не должно быть кнопок для добавления полей'
    );
    window.document.getElementById('profileVo2Max').value = '51.4';
    window.document.getElementById('profileGoalMilestones').value = 'Первая цель\nВторая цель';
    window.document.getElementById('profilePreferredDays').value = 'понедельник, среда, суббота';
    window.document.getElementById('profileFavoriteWorkouts').value = 'бег; силовые';
    window.document.getElementById('profileOtherConstraints').value = 'Не тренироваться поздно';
    window.document.getElementById('profileAverageSleep').value = '8';
    window.document.getElementById('profilePostWorkoutFeeling').value = 'Восстановление за сутки';

    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.ok(savedPayload);
    assert.equal(savedPayload.performance_metrics.vo2max, 51.4);
    assert.deepEqual(savedPayload.training_goals.milestones, ['Первая цель', 'Вторая цель']);
    assert.deepEqual(savedPayload.preferences.preferred_days, ['понедельник', 'среда', 'суббота']);
    assert.deepEqual(savedPayload.preferences.preferred_workouts, ['бег', 'силовые']);
    assert.equal(savedPayload.schedule_constraints.other_constraints, 'Не тренироваться поздно');
    assert.equal(savedPayload.recovery_profile.average_sleep_hours, 8);
    assert.equal(savedPayload.recovery_profile.post_workout_feeling, 'Восстановление за сутки');

    window.close();
});

test('Основной спорт свободный, а уровень подготовки принимает свой вариант', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });

    const loadedProfile = {
        sports_experience: {
            main_sport: 'Скайраннинг',
            level: 'Трейловый ультрамарафонский'
        }
    };
    let savedPayload;
    window.fetch = async (url, options = {}) => {
        if (String(url).endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (String(url).endsWith('/ai-coach/profile') && options.method === 'POST') {
            savedPayload = JSON.parse(options.body);
            return jsonResponse(savedPayload);
        }
        if (String(url).endsWith('/ai-coach/profile')) {
            return jsonResponse(loadedProfile);
        }
        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    const mainSport = window.document.getElementById('profileMainSport');
    const level = window.document.getElementById('profileTrainingLevel');
    const customLevel = window.document.getElementById('profileTrainingLevelCustom');
    assert.equal(mainSport.value, 'Скайраннинг');
    assert.equal(mainSport.hasAttribute('list'), false);
    assert.equal(level.value, '__custom__');
    assert.equal(customLevel.hidden, false);
    assert.equal(customLevel.value, 'Трейловый ультрамарафонский');

    mainSport.value = 'Ориентирование';
    level.value = 'Средний';
    level.dispatchEvent(new window.Event('change', { bubbles: true }));
    assert.equal(customLevel.hidden, true);

    level.value = '__custom__';
    level.dispatchEvent(new window.Event('change', { bubbles: true }));
    assert.equal(customLevel.hidden, false);
    customLevel.value = 'Элитный любительский';

    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(savedPayload.sports_experience.main_sport, 'Ориентирование');
    assert.equal(savedPayload.sports_experience.level, 'Элитный любительский');

    window.close();
});

test('Опыт и режим позволяют одновременно сохранить несколько параметров', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=profile-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });

    let savedPayload;
    window.fetch = async (url, options = {}) => {
        if (String(url).endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (String(url).endsWith('/ai-coach/profile') && options.method === 'POST') {
            savedPayload = JSON.parse(options.body);
            return jsonResponse(savedPayload);
        }
        if (String(url).endsWith('/ai-coach/profile')) {
            return jsonResponse({
                sports_experience: {
                    years: 5,
                    weekly_frequency: 3,
                    competition_experience: 'Участвовал в городском забеге',
                    other_sports: ['Плавание', 'Велоспорт'],
                    main_sport: 'Бег',
                    level: 'Средний'
                }
            });
        }
        return jsonResponse({ configured: false, status: 'disconnected' });
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(window.document.getElementById('profileSportYears').value, '5');
    assert.equal(
        window.document.getElementById('profileWeeklyTrainingFrequency').value,
        '3'
    );
    assert.equal(
        window.document.getElementById('profileCompetitionExperience').value,
        'Участвовал в городском забеге'
    );
    assert.equal(
        window.document.getElementById('profileOtherSports').value,
        'Плавание, Велоспорт'
    );

    window.document.getElementById('profileSportYears').value = '6.5';
    window.document.getElementById('profileWeeklyTrainingFrequency').value = '4';
    window.document.getElementById('profileCompetitionExperience').value =
        'Два полумарафона';
    window.document.getElementById('profileOtherSports').value =
        'Плавание, Скалолазание';
    window.document.getElementById('athleteProfileForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.ok(savedPayload);
    assert.equal(savedPayload.sports_experience.years, 6.5);
    assert.equal(savedPayload.sports_experience.weekly_frequency, 4);
    assert.equal(
        savedPayload.sports_experience.competition_experience,
        'Два полумарафона'
    );
    assert.deepEqual(
        savedPayload.sports_experience.other_sports,
        ['Плавание', 'Скалолазание']
    );

    window.close();
});

test('Смена пароля требует текущий пароль и отправляет CSRF-защищённый запрос', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=account-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    let passwordRequest;
    window.fetch = async (url, options = {}) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (target.endsWith('/auth/password')) {
            passwordRequest = { options };
            return jsonResponse({ status: 'updated' });
        }
        return jsonResponse({});
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    assert.equal(
        window.document.getElementById('accountEmail').textContent,
        'athlete@example.com'
    );
    window.document.getElementById('accountCurrentPassword').value = 'old-password';
    window.document.getElementById('accountNewPassword').value = 'new-password-long-enough';
    window.document.getElementById('accountPasswordForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.ok(passwordRequest);
    assert.equal(passwordRequest.options.method, 'POST');
    assert.equal(passwordRequest.options.credentials, 'same-origin');
    assert.equal(passwordRequest.options.headers['X-CSRF-Token'], 'account-csrf');
    assert.deepEqual(JSON.parse(passwordRequest.options.body), {
        current_password: 'old-password',
        new_password: 'new-password-long-enough'
    });

    window.close();
});

test('Удаление аккаунта требует пароль и явное подтверждение', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=account-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    const requests = [];
    window.confirm = () => true;
    let accountDeleted = false;
    window.fetch = async (url, options = {}) => {
        const target = String(url);
        requests.push({ target, options });
        if (target.endsWith('/auth/me')) {
            if (accountDeleted) {
                return {
                    ok: false,
                    status: 401,
                    json: async () => ({ detail: 'Требуется авторизация.' })
                };
            }
            return jsonResponse({
                id: 7,
                email: 'athlete@example.com',
                full_name: 'Athlete'
            });
        }
        if (target.endsWith('/auth/account/delete')) {
            accountDeleted = true;
            return jsonResponse({ status: 'deleted' });
        }
        return jsonResponse({});
    };

    window.document.getElementById('profileSettingsBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));
    window.document.getElementById('accountDeletePassword').value = 'current-password';
    window.document.getElementById('deleteAccountBtn').click();
    await new Promise(resolve => setTimeout(resolve, 0));

    const deletion = requests.find(request => request.target.endsWith('/auth/account/delete'));
    assert.ok(deletion);
    assert.equal(deletion.options.method, 'POST');
    assert.equal(deletion.options.credentials, 'same-origin');
    assert.equal(deletion.options.headers['X-CSRF-Token'], 'account-csrf');
    assert.deepEqual(JSON.parse(deletion.options.body), {
        current_password: 'current-password'
    });
    assert.equal(window.document.getElementById('profileSettingsModal').style.display, 'none');

    window.close();
});

test('Gemini и Garmin secrets отправляются через CSRF защищённые запросы и очищаются', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=credentials-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    const requests = [];
    window.fetch = async (url, options = {}) => {
        requests.push({ url: String(url), options });
        return jsonResponse({ configured: true });
    };

    window.document.getElementById('geminiApiKey').value = 'private-gemini-key';
    window.document.getElementById('geminiCredentialForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    window.document.getElementById('garminEmail').value = 'athlete@example.com';
    window.document.getElementById('garminPassword').value = 'private-garmin-password';
    window.document.getElementById('garminCredentialForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(requests[0].url, '/api/v1/user-credentials/gemini');
    assert.equal(requests[0].options.method, 'POST');
    assert.equal(requests[0].options.headers['X-CSRF-Token'], 'credentials-csrf');
    assert.deepEqual(JSON.parse(requests[0].options.body), {
        api_key: 'private-gemini-key'
    });
    assert.equal(requests[1].url, '/api/v1/garmin/credentials');
    assert.equal(requests[1].options.headers['X-CSRF-Token'], 'credentials-csrf');
    assert.deepEqual(JSON.parse(requests[1].options.body), {
        email: 'athlete@example.com',
        password: 'private-garmin-password'
    });
    assert.equal(window.document.getElementById('geminiApiKey').value, '');
    assert.equal(window.document.getElementById('garminEmail').value, '');
    assert.equal(window.document.getElementById('garminPassword').value, '');
    assert.equal(window.document.getElementById('deleteGarminCredentialBtn').disabled, false);

    window.close();
});

test('Удаление подключения отправляет DELETE с CSRF и обновляет состояние', async () => {
    const { window } = await createApp();
    window.document.cookie = 'csrf_token=delete-csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    const requests = [];
    window.fetch = async (url, options = {}) => {
        requests.push({ url: String(url), options });
        return jsonResponse({ provider: 'gemini', configured: false });
    };

    const button = window.document.getElementById('deleteGeminiCredentialBtn');
    button.disabled = false;
    button.click();
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, '/api/v1/user-credentials/gemini');
    assert.equal(requests[0].options.method, 'DELETE');
    assert.equal(requests[0].options.headers['X-CSRF-Token'], 'delete-csrf');
    assert.equal(button.disabled, true);
    assert.equal(
        window.document.getElementById('geminiCredentialStatus').textContent,
        'Не настроено'
    );

    window.close();
});

test('Секреты не отправляются по HTTP вне localhost', async () => {
    const { window, calls } = await createApp(null, 'http://app.example.test');
    calls.length = 0;
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async url => {
        calls.push(String(url));
        return jsonResponse({});
    };
    window.document.getElementById('geminiApiKey').value = 'private-key';
    window.document.getElementById('geminiCredentialForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(calls.length, 0);
    assert.match(
        window.document.getElementById('geminiCredentialMessage').textContent,
        /HTTPS/
    );

    window.close();
});

test('AI-анализ отправляется без owner_id и с CSRF-токеном', async () => {
    const { window } = await createApp();
    let request;

    window.document.cookie = 'csrf_token=test%20csrf; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async (url, options) => {
        request = { url: String(url), options };
        return jsonResponse({});
    };

    await window.fetchAICoachAnalysis();

    assert.equal(request.url, '/api/v1/ai-coach/analyze');
    assert.equal(request.options.method, 'POST');
    assert.equal(request.options.headers['X-CSRF-Token'], 'test csrf');
    assert.equal(new URL(request.url, 'http://localhost').search, '');

    window.close();
});

test('Кнопка запускает ручную синхронизацию и обновляет показатели', async () => {
    const { window, calls } = await createApp();
    const button = window.document.getElementById('garminSyncManualBtn');
    const label = button.querySelector('span');
    const status = window.document.getElementById('garminStatus');
    const syncResponse = deferred();
    const metricsResponse = deferred();
    let resolveMetricsRequested;
    const metricsRequested = new Promise((resolve) => {
        resolveMetricsRequested = resolve;
    });

    calls.length = 0;
    window.document.cookie = 'csrf_token=sync-csrf-token; path=/';
    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = (url, options) => {
        calls.push({ url: String(url), options });

        if (String(url).endsWith('/sync')) {
            return syncResponse.promise;
        }

        if (String(url).endsWith('/sync/step')) {
            return Promise.resolve(jsonResponse({ status: 'success' }));
        }

        if (String(url).includes('/metrics')) {
            resolveMetricsRequested();
            return metricsResponse.promise;
        }

        return Promise.resolve(jsonResponse({}));
    };

    button.click();

    assert.equal(button.disabled, true);
    assert.equal(label.textContent, 'Синхронизация...');
    assert.equal(status.textContent, 'Выполняется синхронизация Garmin...');

    syncResponse.resolve({
        ok: true,
        status: 202,
        json: async () => ({
            status: 'queued',
            execution_mode: 'browser_batches'
        })
    });

    await metricsRequested;

    assert.equal(status.textContent, 'Garmin: синхронизация завершена');
    assert.equal(calls[0].options.method, 'POST');
    assert.equal(
        calls[0].options.headers['Content-Type'],
        'application/json'
    );
    assert.equal(
        calls[0].options.headers['X-CSRF-Token'],
        'sync-csrf-token'
    );
    const stepCall = calls.find(call => call.url.endsWith('/sync/step'));
    assert.ok(stepCall);
    assert.equal(stepCall.options.method, 'POST');
    assert.equal(stepCall.options.headers['X-CSRF-Token'], 'sync-csrf-token');
    assert.ok(
        calls.some(call => call.url.includes('/metrics')),
        'После синхронизации показатели должны быть загружены заново'
    );

    metricsResponse.resolve(jsonResponse({
        status: 'success',
        status_message: 'Данные Garmin Connect загружены из базы данных'
    }));

    await new Promise(resolve => setTimeout(resolve, 0));

    // Обновление метрик не должно перезаписывать статус синхронизации.
    assert.equal(
        status.textContent,
        'Garmin: синхронизация завершена',
        'Статус ручной синхронизации должен сохраниться после обновления метрик'
    );

    assert.equal(button.disabled, false);
    assert.equal(label.textContent, 'Синхронизация с Garmin');

    window.close();
});

test('HTTP 409 корректно обрабатывается при повторной синхронизации', async () => {
    const { window, calls } = await createApp();

    const button = window.document.getElementById('garminSyncManualBtn');
    const label = button.querySelector('span');
    const status = window.document.getElementById('garminStatus');

    calls.length = 0;
    window.__setCurrentUserForTest({ id: 7 });

    window.fetch = async (url) => {
        calls.push(String(url));

        return {
            ok: false,
            status: 409,
            json: async () => ({
                detail: 'Синхронизация уже выполняется.'
            })
        };
    };

    button.click();

    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(
        status.textContent,
        'Синхронизация уже выполняется.'
    );

    assert.equal(button.disabled, false);

    assert.equal(
        label.textContent,
        'Синхронизация с Garmin'
    );

    assert.equal(
        calls.filter(url => url.endsWith('/sync')).length,
        1
    );

    assert.equal(
        calls.some(url => url.includes('/metrics')),
        false,
        'При HTTP 409 повторная загрузка метрик не нужна'
    );

    window.close();
});

test('Ошибка ручной синхронизации отображается пользователю', async () => {
    const { window } = await createApp();

    const button = window.document.getElementById('garminSyncManualBtn');
    const label = button.querySelector('span');
    const status = window.document.getElementById('garminStatus');

    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async () => ({
        ok: false,
        status: 500,
        json: async () => ({
            detail: 'Ошибка сервера Garmin'
        })
    });

    button.click();

    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(
        status.textContent,
        'Ошибка сервера Garmin'
    );

    assert.equal(button.disabled, false);

    assert.equal(
        label.textContent,
        'Синхронизация с Garmin'
    );

    window.close();
});

test('Отображаются все показатели Garmin', async () => {
    const { window } = await createApp();

    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async () => jsonResponse({
        status: 'success',
        status_message: 'Данные успешно загружены',
        daily: {
            steps: 12500,
            calories: {
                total: 2500,
                active: 700,
                basal: 1800
            },
            heart_rate: {
                resting: 52,
                average: 75,
                minimum: 45,
                maximum: 165
            },
            stress: {
                average_stress_level: 32
            },
            sleep: {
                hours: 8,
                deep_hours: 1.5,
                light_hours: 4.25,
                rem_hours: 2,
                awake_hours: 0.5
            }
        },
        last_activity: {
            activityName: 'Running',
            started_at: '2026-11-20T12:30:00Z',
            duration_seconds: 3661
        }
    });

    await window.fetchGarminMetrics('2026-11-19');

    assert.equal(getText(window, 'stepsMetric'), '12500 шагов');

    assert.equal(getText(window, 'caloriesTotal'), '2500 ккал');
    assert.equal(getText(window, 'caloriesActive'), '700 ккал');
    assert.equal(getText(window, 'caloriesBasal'), '1800 ккал');

    assert.equal(getText(window, 'heartResting'), '52 уд/мин');
    assert.equal(getText(window, 'heartMin'), '45 уд/мин');
    assert.equal(getText(window, 'heartMax'), '165 уд/мин');

    assert.equal(getText(window, 'stressAverage'), '32');

    assert.equal(getText(window, 'sleepHours'), '8 ч 00 мин');
    assert.equal(getText(window, 'sleepDeep'), '1 ч 30 мин');
    assert.equal(getText(window, 'sleepLight'), '4 ч 15 мин');
    assert.equal(getText(window, 'sleepRem'), '2 ч 0 мин');
    assert.equal(getText(window, 'sleepAwake'), '30 мин');

    assert.equal(getText(window, 'lastActivityMetric'), 'Running');
    assert.equal(getText(window, 'activityStartedAt'), '20.11.2026, 14:30');
    assert.equal(getText(window, 'activityDuration'), '1 ч 1 мин 1 сек');
    assert.equal(getText(window, 'garminStatus'), 'Данные успешно загружены');

    window.close();
});

test('Отсутствующие показатели не затираются строкой null', async () => {
    const { window } = await createApp();

    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async () => jsonResponse({
        daily: {
            steps: null,
            calories: {
                total: null,
                active: 300,
                basal: null
            },
            heart_rate: {
                resting: null,
                average: 70,
                minimum: null,
                maximum: 150
            },
            stress: null,
            sleep: {
                hours: null,
                deep_hours: 1,
                light_hours: null,
                rem_hours: 2,
                awake_hours: 0
            }
        }
    });

    await window.fetchGarminMetrics('2026-11-19');

    assert.equal(getText(window, 'stepsMetric'), 'Нет данных');

    assert.equal(getText(window, 'caloriesTotal'), 'Нет данных');
    assert.equal(getText(window, 'caloriesActive'), '300 ккал');
    assert.equal(getText(window, 'caloriesBasal'), 'Нет данных');

    assert.equal(getText(window, 'heartResting'), 'Нет данных');
    assert.equal(getText(window, 'heartMin'), 'Нет данных');
    assert.equal(getText(window, 'heartMax'), '150 уд/мин');

    assert.equal(getText(window, 'stressAverage'), 'Нет данных');

    assert.equal(getText(window, 'sleepHours'), 'Нет данных');
    assert.equal(getText(window, 'sleepDeep'), '1 ч 0 мин');
    assert.equal(getText(window, 'sleepLight'), 'Нет данных');
    assert.equal(getText(window, 'sleepRem'), '2 ч 0 мин');
    assert.equal(getText(window, 'sleepAwake'), '--');

    window.close();
});

test('Устаревший запрос не перезаписывает новые данные', async () => {
    const { window } = await createApp();

    window.__setCurrentUserForTest({ id: 7 });
    const first = deferred();
    const second = deferred();

    let requestNumber = 0;

    window.fetch = () => {
        requestNumber++;

        return requestNumber === 1
            ? first.promise
            : second.promise;
    };

    const oldRequest = window.fetchGarminMetrics('2026-11-18');
    const newRequest = window.fetchGarminMetrics('2026-11-19');

    second.resolve(jsonResponse({
        daily: { steps: 20000 }
    }));

    await newRequest;

    first.resolve(jsonResponse({
        daily: { steps: 10000 }
    }));

    await oldRequest;

    assert.equal(
        getText(window, 'stepsMetric'),
        '20000 шагов',
        'Старый запрос не должен перезаписать результат нового'
    );

    window.close();
});

test('Переход с 29 февраля на невисокосный год корректен', async () => {
    const { window, calls } = await createApp(
        new Date(2024, 1, 29)
    );

    const select = window.document.getElementById('yearSelector');

    const nonLeapYear = Array.from(select.options)
        .map(option => Number(option.value))
        .find(year =>
            year % 4 !== 0 ||
            (year % 100 === 0 && year % 400 !== 0)
        );

    assert.ok(nonLeapYear, 'Нужен невисокосный год');

    calls.length = 0;
    window.__setCurrentUserForTest({ id: 7 });

    select.value = String(nonLeapYear);

    select.dispatchEvent(
        new window.Event('change', { bubbles: true })
    );

    assert.equal(
        window.__getSelectedDateForTest().getFullYear(),
        nonLeapYear,
        'Выбранный год должен измениться'
    );

    assert.equal(
        window.__getSelectedDateForTest().getMonth(),
        1,
        'Месяц должен остаться февралем'
    );

    assert.equal(
        window.__getSelectedDateForTest().getDate(),
        28,
        '29 февраля должно корректно перейти на 28 февраля'
    );

    assert.equal(
        calls.some(url => url.includes('/metrics')),
        false,
        'Переключение года не должно запускать запрос Garmin'
    );

    window.close();
});

test('Кнопка закрытия модального окна работает', async () => {
    const { window, closeButton } = await createApp();

    const modal = window.document.getElementById('dayDetailModal');
    modal.style.display = 'flex';

    closeButton.click();

    assert.equal(
        modal.style.display,
        'none',
        'Модальное окно должно закрываться'
    );

    window.close();
});

test('Ошибка API корректно обрабатывается', async () => {
    const { window } = await createApp();

    window.__setCurrentUserForTest({ id: 7 });
    window.fetch = async () => {
        throw new Error('Network error');
    };

    await window.fetchGarminMetrics('2026-11-19');

    assert.equal(getText(window, 'stepsMetric'), 'Нет данных');
    assert.equal(getText(window, 'caloriesTotal'), 'Нет данных');
    assert.equal(getText(window, 'heartResting'), 'Нет данных');
    assert.equal(getText(window, 'sleepHours'), 'Нет данных');
    assert.equal(getText(window, 'sleepAwake'), 'Нет данных');

    assert.equal(
        getText(window, 'garminStatus'),
        'Не удалось загрузить последние показатели Garmin Connect.'
    );

    window.close();
});

test('реальный HTML содержит все элементы метрик Garmin', () => {
    const realHtml = readFileSync(
        new URL('../static/index.html', import.meta.url),
        'utf8'
    );

    for (const id of [
        'heartResting',
        'heartMin',
        'heartMax',
        'stressAverage',
        'profileSettingsBtn',
        'profileSettingsModal',
        'profileTabButton',
        'connectionsTabButton',
        'accountEmail',
        'accountCurrentPassword',
        'accountNewPassword',
        'accountDeletePassword',
        'deleteAccountBtn',
        'profileDateOfBirth',
        'profilePrimaryGoal',
        'weightHistoryList',
        'addWeightMeasurementBtn',
        'weightHistoryChart',
        'profileSportYears',
        'profileWeeklyTrainingFrequency',
        'profileCompetitionExperience',
        'profileOtherSports',
        'profileVo2Max',
        'profileRestingHeartRate',
        'profileGoalEvent',
        'profileGoalMilestones',
        'profilePreferredDays',
        'profileUnavailableDays',
        'profileAverageSleep',
        'profileHealthLimitations',
        'geminiApiKey',
        'garminEmail',
        'garminPassword',
    ]) {
        assert.match(
            realHtml,
            new RegExp(`id="${id}"`),
            `В static/index.html отсутствует элемент ${id}`
        );
    }
});

test('реальная страница показывает ввод самочувствия без обязательных полей', () => {
    const document = new JSDOM(INDEX_SOURCE).window.document;
    const form = document.getElementById('wellbeingForm');
    const garminDetails = document.querySelector('.garmin-data-details');
    const wellbeingDetails = document.querySelector('.wellbeing-section');

    assert.ok(form);
    assert.ok(garminDetails);
    assert.ok(wellbeingDetails);
    assert.equal(garminDetails.open, false);
    assert.equal(wellbeingDetails.open, false);
    for (const name of [
        'sleep_duration_hours',
        'sleep_quality',
        'readiness',
        'fatigue',
        'muscle_soreness',
        'resting_heart_rate',
        'hrv_ms',
        'spo2_percent',
        'steps',
    ]) {
        const field = form.querySelector(`[name="${name}"]`);
        assert.ok(field, `Отсутствует поле ${name}`);
        assert.equal(field.required, false, `${name} не должно быть обязательным`);
    }
});

test('реальная страница обновляет кэшированные файлы дневника активности', () => {
    assert.match(INDEX_SOURCE, /id="profileLanguage"/);
    assert.match(INDEX_SOURCE, /id="profileTimezone"/);
    assert.match(INDEX_SOURCE, /id="registerLanguage"/);
    assert.match(INDEX_SOURCE, /Профиль\/Настройки/);
    assert.match(
        INDEX_SOURCE,
        /<script src="i18n\.js\?v=\d{8}-[a-z-]+" defer><\/script>/
    );
    assert.match(
        INDEX_SOURCE,
        /<script src="app\.js\?v=\d{8}-i18n" defer><\/script>/
    );
    assert.match(
        INDEX_SOURCE,
        /<link rel="stylesheet" href="styles\.css\?v=\d{8}-mobile-layout">/
    );
    assert.doesNotMatch(
        APP_SOURCE,
        /Записи тренировок и пульса Garmin за этот день/
    );
});
