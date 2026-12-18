import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { JSDOM } from 'jsdom';

const I18N_SOURCE = readFileSync(
    new URL('../static/i18n.js', import.meta.url),
    'utf8'
);
const INDEX_SOURCE = readFileSync(
    new URL('../static/index.html', import.meta.url),
    'utf8'
);

test('interface language can switch and translates newly rendered text', async () => {
    const dom = new JSDOM(
        '<!doctype html><html lang="ru"><head><title>Sport Diary App — Главная</title></head><body><button id="profile">Профиль/Настройки</button><button id="workout">Добавить тренировку</button></body></html>',
        {
            runScripts: 'outside-only',
            url: 'https://sport-diary.example/',
        }
    );
    const { window } = dom;
    window.eval(I18N_SOURCE);
    window.document.dispatchEvent(new window.Event('DOMContentLoaded'));

    assert.equal(
        window.document.getElementById('profile').textContent,
        'Profile / Settings'
    );
    assert.equal(window.document.documentElement.lang, 'en');
    assert.equal(window.document.title, 'Sport Diary — Home');

    window.AppI18n.setLanguage('uk');
    assert.equal(
        window.document.getElementById('profile').textContent,
        'Профіль / Налаштування'
    );
    assert.equal(window.document.documentElement.lang, 'uk');

    window.AppI18n.setLanguage('ru');
    assert.equal(
        window.document.getElementById('profile').textContent,
        'Профиль/Настройки'
    );
    const dynamicText = window.document.createElement('span');
    dynamicText.textContent = 'Добавить тренировку';
    window.document.body.appendChild(dynamicText);
    await new Promise(resolve => window.setTimeout(resolve, 0));
    assert.equal(dynamicText.textContent, 'Добавить тренировку');

    window.AppI18n.setLanguage('en');
    assert.equal(dynamicText.textContent, 'Add workout');
    const dynamicMessages = [
        'Войдите, чтобы получить рекомендации AI-коуча.',
        'Не удалось загрузить рекомендации AI-коуча.',
        'Рекомендации сформированы на основе текущих данных.',
        'Состояние: Анализ тренировочной нагрузки завершен.',
        'Требуется авторизация',
        'Пока нет корректных датированных измерений веса.',
    ].map(text => {
        const element = window.document.createElement('span');
        element.textContent = text;
        window.document.body.appendChild(element);
        return element;
    });
    await new Promise(resolve => window.setTimeout(resolve, 0));
    assert.deepEqual(
        dynamicMessages.map(element => element.textContent),
        [
            'Log in to get AI Coach recommendations.',
            'Could not load AI Coach recommendations.',
            'Recommendations are based on the current data.',
            'Status: Training load analysis completed.',
            'Authentication required',
            'There are no valid dated weight measurements yet.',
        ]
    );
    window.AppI18n.setLanguage('uk');
    assert.equal(
        dynamicMessages[1].textContent,
        'Не вдалося завантажити рекомендації AI-коуча.'
    );
    assert.equal(
        dynamicMessages[2].textContent,
        'Рекомендації сформовано на основі поточних даних.'
    );
    assert.equal(
        dynamicMessages[3].textContent,
        'Стан: Аналіз тренувального навантаження завершено.'
    );
    window.AppI18n.setLanguage('ru');
    assert.equal(
        dynamicMessages[2].textContent,
        'Рекомендации сформированы на основе текущих данных.'
    );
    assert.equal(
        dynamicMessages[3].textContent,
        'Состояние: Анализ тренировочной нагрузки завершен.'
    );
    assert.equal(window.localStorage.getItem('sport-diary-language'), 'ru');
    dom.window.close();
});

test('Garmin and wellbeing statuses translate when the interface language changes', async () => {
    const dom = new JSDOM('<!doctype html><html><body></body></html>', {
        runScripts: 'outside-only',
        url: 'https://sport-diary.example/',
    });
    const { window } = dom;
    window.eval(I18N_SOURCE);
    await new Promise(resolve => {
        window.document.addEventListener('DOMContentLoaded', resolve, { once: true });
    });
    const messages = [
        'Последние дневные показатели Garmin загружены из локальной базы.',
        'Синхронизация: 12/14/2026, 11:24',
        'На эту дату показателей нет. Источник новых значений: ручной ввод.',
        'Источник сохранённых показателей: ручной ввод, Garmin Connect',
    ].map(text => {
        const element = window.document.createElement('p');
        element.textContent = text;
        window.document.body.appendChild(element);
        return element;
    });
    await new Promise(resolve => window.setTimeout(resolve, 0));
    assert.deepEqual(messages.map(element => element.textContent), [
        'The latest daily Garmin metrics were loaded from the local database.',
        'Synced: 12/14/2026, 11:24',
        'There are no metrics for this date. New values will be entered manually.',
        'Source of saved metrics: manual entry, Garmin Connect',
    ]);

    window.AppI18n.setLanguage('uk');
    assert.deepEqual(messages.map(element => element.textContent), [
        'Останні добові показники Garmin завантажено з локальної бази.',
        'Синхронізація: 12/14/2026, 11:24',
        'На цю дату показників немає. Джерело нових значень: ручне введення.',
        'Джерело збережених показників: ручне введення, Garmin Connect',
    ]);
    window.AppI18n.setLanguage('ru');
    assert.equal(messages[1].textContent, 'Синхронизация: 12/14/2026, 11:24');
    dom.window.close();
});

test('messages across profile, connections and workout sections use the selected language', async () => {
    const dom = new JSDOM('<!doctype html><html><body></body></html>', {
        runScripts: 'outside-only',
        url: 'https://sport-diary.example/',
    });
    const { window } = dom;
    window.eval(I18N_SOURCE);
    await new Promise(resolve => {
        window.document.addEventListener('DOMContentLoaded', resolve, { once: true });
    });
    const sourceMessages = [
        'Сохранение ключа...',
        'Ключ сохранён.',
        'Не удалось сохранить ключ.',
        'Данные Garmin сохранены.',
        'Расписание Garmin сохранено.',
        'Профиль сохранён.',
        'Показатели сохранены.',
        'Тренировка сохранена.',
        'Выполняется синхронизация Garmin...',
        'Garmin: синхронизация завершена частично',
        'Войдите, чтобы сохранять самочувствие.',
        'Минуты должны быть в диапазоне от 0 до 59.',
    ];
    const messages = sourceMessages.map(text => {
        const element = window.document.createElement('p');
        element.textContent = text;
        window.document.body.appendChild(element);
        return element;
    });
    await new Promise(resolve => window.setTimeout(resolve, 0));

    assert.deepEqual(messages.map(element => element.textContent), [
        'Saving key...',
        'Key saved.',
        'Could not save the key.',
        'Garmin credentials saved.',
        'Garmin schedule saved.',
        'Profile saved.',
        'Metrics saved.',
        'Workout saved.',
        'Garmin sync is in progress...',
        'Garmin: sync partially complete',
        'Log in to save wellbeing metrics.',
        'Minutes must be between 0 and 59.',
    ]);

    window.AppI18n.setLanguage('uk');
    assert.deepEqual(messages.map(element => element.textContent), [
        'Збереження ключа...',
        'Ключ збережено.',
        'Не вдалося зберегти ключ.',
        'Облікові дані Garmin збережено.',
        'Розклад Garmin збережено.',
        'Профіль збережено.',
        'Показники збережено.',
        'Тренування збережено.',
        'Виконується синхронізація Garmin...',
        'Garmin: синхронізацію завершено частково',
        'Увійдіть, щоб зберігати показники самопочуття.',
        'Кількість хвилин має бути від 0 до 59.',
    ]);
    dom.window.close();
});

test('main page exposes translated registration and profile language selectors', () => {
    const dom = new JSDOM(INDEX_SOURCE, {
        runScripts: 'outside-only',
        url: 'https://sport-diary.example/',
    });
    const { window } = dom;
    window.eval(I18N_SOURCE);
    window.document.dispatchEvent(new window.Event('DOMContentLoaded'));

    assert.equal(
        window.document.querySelector('#profileSettingsBtn span').textContent,
        'Profile / Settings'
    );
    assert.equal(window.document.querySelector('#registerLanguage').value, 'en');
    assert.equal(window.document.querySelector('#profileLanguage').value, 'en');

    window.AppI18n.setLanguage('uk');
    assert.equal(
        window.document.querySelector('#profileSettingsBtn span').textContent,
        'Профіль / Налаштування'
    );
    assert.equal(window.document.documentElement.lang, 'uk');
    dom.window.close();
});
