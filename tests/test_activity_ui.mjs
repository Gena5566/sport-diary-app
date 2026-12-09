import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const HTML = readFileSync(
    new URL('../static/activity.html', import.meta.url),
    'utf8'
);
const SCRIPT = readFileSync(
    new URL('../static/activity.js', import.meta.url),
    'utf8'
);

async function renderActivity(
    activity,
    url = 'http://localhost/activity.html',
    fetchHandler = null
) {
    const dom = new JSDOM(HTML, {
        runScripts: 'outside-only',
        url
    });
    const { window } = dom;
    const requests = [];
    window.fetch = async (url, options = {}) => {
        requests.push({ url: String(url), options });
        if (fetchHandler) return fetchHandler(String(url), options);
        if (String(url).endsWith('/auth/me')) {
            return { ok: false };
        }
        return {
            ok: true,
            json: async () => ({ status: 'success', activity })
        };
    };

    const ready = new Promise(resolve => {
        window.document.addEventListener('DOMContentLoaded', resolve, { once: true });
    });
    window.eval(SCRIPT);
    await ready;
    await new Promise(resolve => setTimeout(resolve, 0));
    return { dom, window, requests };
}

test('страница активности загружает подробности выбранной тренировки из дневника', async () => {
    const { dom, window, requests } = await renderActivity(
        {
            id: 42,
            title: 'Тренировка Garmin',
            training_type: 'running',
            duration_seconds: 3600,
            garmin_details: null,
            segments: [],
            garmin_sets: [],
            strength_summary: null,
        },
        'http://localhost/activity.html?workout_id=42'
    );

    assert.ok(requests.some(request =>
        request.url === 'http://localhost/api/v1/garmin/activity/latest?workout_id=42'
    ));
    assert.equal(
        window.document.getElementById('activityPageTitle').textContent,
        'Подробная информация о тренировке'
    );
    assert.equal(
        window.document.getElementById('activityTitle').textContent,
        'Тренировка Garmin'
    );
    assert.equal(
        window.document.getElementById('durationValue').textContent,
        '1 ч 0 мин 0 сек'
    );

    window.close();
    dom.window.close();
});

test('редактирование сохраняет изменения через CSRF-защищённый PATCH', async () => {
    const activity = {
        id: 42,
        title: 'Тренировка Garmin',
        training_type: 'running',
        status: 'completed',
        started_at: '2026-12-01T10:00:00',
        duration_seconds: 3600,
        distance_meters: 5000,
        garmin_details: null,
        segments: [],
        garmin_sets: [],
        strength_summary: null,
    };
    let patchRequest;
    const { dom, window } = await renderActivity(
        activity,
        'http://localhost/activity.html?workout_id=42',
        async (url, options) => {
            if (url.endsWith('/auth/me')) return { ok: true, json: async () => ({ id: 1 }) };
            if (url.endsWith('/activity/latest?workout_id=42')) {
                return { ok: true, json: async () => ({ status: 'success', activity }) };
            }
            if (url === '/api/v1/workouts/42') {
                patchRequest = { url, options };
                const updated = {
                    ...activity,
                    ...JSON.parse(options.body),
                    title: 'Обновлённая тренировка',
                    distance_meters: 7250,
                };
                return { ok: true, json: async () => updated };
            }
            throw new Error(`Unexpected request: ${url}`);
        }
    );

    window.document.cookie = 'csrf_token=activity-edit-csrf; path=/';
    const editButton = window.document.getElementById('editActivityButton');
    editButton.click();
    assert.equal(
        window.document.getElementById('editActivityTitle').value,
        'Тренировка Garmin'
    );
    assert.equal(
        window.document.getElementById('editActivityStartedAt').value,
        '2026-12-01T12:00'
    );
    assert.equal(
        window.document.getElementById('editActivityDurationHours').value,
        '1'
    );
    assert.equal(
        window.document.getElementById('editActivityDurationMinutes').value,
        '0'
    );

    window.document.getElementById('editActivityTitle').value =
        'Обновлённая тренировка';
    window.document.getElementById('editActivityDistance').value = '7250';
    window.document.getElementById('editActivityDurationHours').value = '1';
    window.document.getElementById('editActivityDurationMinutes').value = '15';
    window.document.getElementById('activityEditForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(patchRequest.url, '/api/v1/workouts/42');
    assert.equal(patchRequest.options.method, 'PATCH');
    assert.equal(patchRequest.options.credentials, 'same-origin');
    assert.equal(
        patchRequest.options.headers['X-CSRF-Token'],
        'activity-edit-csrf'
    );
    const payload = JSON.parse(patchRequest.options.body);
    assert.equal(payload.title, 'Обновлённая тренировка');
    assert.equal(payload.distance_meters, 7250);
    assert.equal(payload.duration_seconds, 4500);
    assert.equal(payload.started_at, '2026-12-01T10:00:00.000Z');
    assert.equal(
        window.document.getElementById('activityTitle').textContent,
        'Обновлённая тренировка'
    );
    assert.equal(
        window.document.getElementById('activityEditMessage').textContent,
        'Изменения сохранены.'
    );

    window.close();
    dom.window.close();
});

test('редактор длительности не принимает минуты больше 59', async () => {
    const activity = {
        id: 43,
        title: 'Пробежка',
        status: 'completed',
        duration_seconds: 1800,
        garmin_details: null,
        segments: [],
        garmin_sets: [],
        strength_summary: null,
    };
    const requests = [];
    const { dom, window } = await renderActivity(
        activity,
        'http://localhost/activity.html?workout_id=43',
        async (url, options) => {
            requests.push({ url, options });
            if (url.endsWith('/auth/me')) return { ok: true, json: async () => ({ id: 1 }) };
            if (url.endsWith('/activity/latest?workout_id=43')) {
                return { ok: true, json: async () => ({ status: 'success', activity }) };
            }
            throw new Error(`Unexpected request: ${url}`);
        }
    );
    window.document.getElementById('editActivityButton').click();
    window.document.getElementById('editActivityDurationHours').value = '1';
    window.document.getElementById('editActivityDurationMinutes').value = '60';
    window.document.getElementById('activityEditForm').dispatchEvent(
        new window.Event('submit', { bubbles: true, cancelable: true })
    );
    await new Promise(resolve => setTimeout(resolve, 0));

    assert.equal(
        window.document.getElementById('activityEditMessage').textContent,
        'Минуты должны быть в диапазоне от 0 до 59.'
    );
    assert.equal(
        requests.some(request => request.options.method === 'PATCH'),
        false
    );

    window.close();
    dom.window.close();
});

test('зоны ЧСС отображают low_boundary и не превращают неизвестный процент в 0%', async () => {
    const { dom, window } = await renderActivity({
        title: 'Пробежка',
        garmin_details: {
            hr_zones: [
                {
                    zone_number: 1,
                    seconds: 120,
                    low_boundary: 100,
                    percentage: null
                },
                {
                    zone_number: 2,
                    seconds: 300,
                    low_boundary: 120,
                    percentage: 50
                }
            ]
        },
        segments: [],
        garmin_sets: [],
        strength_summary: { source: 'garmin' }
    });

    const zones = window.document.querySelectorAll('.activity-zone');
    assert.equal(zones.length, 2);
    assert.match(zones[0].textContent, /2 мин 0 сек · —/);
    assert.match(zones[0].textContent, /Нижняя граница: 100 уд\/мин/);
    assert.equal(zones[0].querySelector('.activity-zone-bar').style.width, '0%');
    assert.match(zones[0].querySelector('.activity-zone-track').getAttribute('aria-label'), /неизвестен/);
    assert.match(zones[1].textContent, /5 мин 0 сек · 50%/);
    assert.match(zones[1].textContent, /Нижняя граница: 120 уд\/мин/);

    window.close();
    dom.window.close();
});

test('Activity отображает Garmin strength sets, summary, сегменты и локальные упражнения', async () => {
    const { dom, window } = await renderActivity({
        title: 'Силовая тренировка',
        garmin_details: null,
        strength_summary: {
            source: 'garmin',
            total_exercises: 1,
            total_sets: 1,
            total_rest_periods: 1,
            total_repetitions: 8,
            work_time_seconds: 40,
            rest_time_seconds: 90,
            average_set_duration_seconds: 40
        },
        garmin_sets: [{
            set_type: 'ACTIVE',
            repetition_count: 8,
            weight: 60,
            weight_unit: 'KILOGRAM',
            duration_seconds: 40,
            exercise_name: 'BENCH_PRESS',
            exercise_category: 'STRENGTH'
        }],
        segments: [{
            name: 'Основной блок',
            segment_type: 'strength',
            duration_seconds: 600,
            groups: [{
                group_type: 'superset',
                name: 'Суперсет A',
                rounds_count: 3,
                rest_seconds: 60
            }],
            exercises: [{
                exercise_name: 'Жим лёжа',
                sets: [{
                    set_number: 1,
                    repetitions: 10,
                    weight_kg: 50,
                    duration_seconds: 35,
                    rest_seconds: 90
                }]
            }]
        }]
    });

    const section = window.document.getElementById('activityStrengthSection');
    assert.equal(section.hidden, false);
    assert.match(window.document.getElementById('strengthSummary').textContent, /Общее число повторений/);
    assert.match(window.document.getElementById('strengthSummary').textContent, /8/);
    assert.match(window.document.getElementById('garminStrengthSets').textContent, /BENCH_PRESS/);
    assert.match(window.document.getElementById('garminStrengthSets').textContent, /60 KILOGRAM/);
    assert.match(window.document.getElementById('activitySegments').textContent, /Основной блок/);
    assert.match(window.document.getElementById('activitySegments').textContent, /Суперсет A/);
    assert.match(window.document.getElementById('activitySegments').textContent, /Жим лёжа/);
    assert.match(window.document.getElementById('activitySegments').textContent, /10 повт./);

    window.close();
    dom.window.close();
});

test('силовая тренировка остаётся видимой, пока данные Garmin ожидают синхронизации', async () => {
    const { dom, window } = await renderActivity({
        id: 276,
        activity_id: 'garmin-activity-276',
        title: 'Силовая тренировка',
        training_type: 'strength_training',
        duration_seconds: 3358,
        garmin_details: {
            resource_status: {
                summary: { status: 'pending' },
                hr_zones: { status: 'pending' },
                exercise_sets: { status: 'pending' }
            }
        },
        strength_summary: {
            source: 'local',
            total_exercises: 0,
            total_sets: 0,
            total_rest_periods: 0,
            total_repetitions: 0
        },
        garmin_sets: [],
        segments: []
    });

    assert.equal(
        window.document.getElementById('activityStrengthSection').hidden,
        false
    );
    assert.match(
        window.document.getElementById('strengthSyncStatus').textContent,
        /следующей синхронизации Garmin/
    );
    assert.match(
        window.document.getElementById('trainingEffectSyncStatus').textContent,
        /следующей синхронизации Garmin/
    );
    assert.match(
        window.document.getElementById('heartRateZonesSyncStatus').textContent,
        /следующей синхронизации Garmin/
    );
    assert.equal(
        window.document.getElementById('durationValue').textContent,
        '55 мин 58 сек'
    );

    window.close();
    dom.window.close();
});

test('силовая сводка показывает общее число подходов и среднее время подхода', async () => {
    const { dom, window } = await renderActivity({
        id: 277,
        activity_id: 'garmin-activity-277',
        title: 'Силовая тренировка',
        training_type: 'strength_training',
        duration_seconds: 900,
        garmin_details: {
            resource_status: {
                exercise_sets: { status: 'success' }
            }
        },
        strength_summary: {
            source: 'garmin',
            total_exercises: 0,
            total_sets: 0,
            total_rest_periods: 0,
            total_records: 0,
            total_repetitions: 0,
            work_time_seconds: null,
            rest_time_seconds: null,
            average_set_duration_seconds: null
        },
        garmin_sets: [],
        segments: []
    });

    const summary = window.document.getElementById('strengthSummary').textContent;
    assert.match(summary, /Общее число подходов/);
    assert.match(summary, /Среднее время подхода/);
    assert.match(
        window.document.getElementById('strengthSyncStatus').textContent,
        /не предоставил данные подходов/
    );

    window.close();
    dom.window.close();
});
