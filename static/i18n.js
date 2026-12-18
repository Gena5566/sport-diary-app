(function () {
    'use strict';

    const pageTitleSource = document.title;
    const translations = {
        en: {
            'Привет,': 'Hello,',
            'Атлет': 'Athlete',
            '0 дней': '0 days',
            'Выйти': 'Log out',
            'Войти': 'Log in',
            'Данные Garmin Connect': 'Garmin Connect data',
            '(необязательно)': '(optional)',
            'Шаги': 'Steps',
            'Загрузка...': 'Loading...',
            'Калории': 'Calories',
            'Общие:': 'Total:',
            'Активные:': 'Active:',
            'Базальные:': 'Resting:',
            'Пульс': 'Heart rate',
            'Покой:': 'Resting:',
            'Мин:': 'Min:',
            'Макс:': 'Max:',
            'Стресс': 'Stress',
            'Средний уровень:': 'Average:',
            'Сон': 'Sleep',
            'Общий:': 'Total:',
            'Глубокий:': 'Deep:',
            'Лёгкий:': 'Light:',
            'Быстрый сон:': 'REM:',
            'Бодрствование:': 'Awake:',
            'Последняя активность': 'Latest activity',
            'Дата и время неизвестны': 'Date and time unavailable',
            'Длительность неизвестна': 'Duration unavailable',
            'Подробнее →': 'Details →',
            'Загрузка данных устройства...': 'Loading device data...',
            'Время получения неизвестно': 'Update time unavailable',
            'Самочувствие и восстановление': 'Wellbeing and recovery',
            'Заполняйте только те показатели, которые хотите отслеживать. Устройства не обязательны.':
                'Fill in only the metrics you want to track. A device is not required.',
            'Дата записи': 'Entry date',
            'Продолжительность, часов': 'Duration, hours',
            'Качество сна': 'Sleep quality',
            'Не указано': 'Not specified',
            '1 — очень плохое': '1 — very poor',
            '2 — плохое': '2 — poor',
            '3 — среднее': '3 — fair',
            '4 — хорошее': '4 — good',
            '5 — отличное': '5 — excellent',
            'Заснул': 'Fell asleep',
            'Проснулся': 'Woke up',
            'Самочувствие (оценка 1–10)': 'Wellbeing (1–10)',
            'Общая готовность': 'Overall readiness',
            'Усталость': 'Fatigue',
            'Мышечная боль': 'Muscle soreness',
            'Дополнительные показатели (необязательно)': 'Additional metrics (optional)',
            'ЧСС покоя, уд/мин': 'Resting heart rate, bpm',
            'HRV, мс': 'HRV, ms',
            'Стресс, баллы': 'Stress score',
            'SpO₂, %': 'SpO₂, %',
            'Температура тела, °C': 'Body temperature, °C',
            'Калории, ккал': 'Calories, kcal',
            'Дистанция, км': 'Distance, km',
            'Активное время, минут': 'Active time, minutes',
            'Источник заполненных значений: ручной ввод': 'Source for entered values: manual',
            'На эту дату показателей нет. Источник новых значений: ручной ввод.':
                'There are no metrics for this date. New values will be entered manually.',
            'Последние дневные показатели Garmin загружены из локальной базы.':
                'The latest daily Garmin metrics were loaded from the local database.',
            'Дневные показатели Garmin пока недоступны. Показаны последние сохранённые данные.':
                'Daily Garmin metrics are not yet available. Showing the latest saved data.',
            'В базе данных пока нет сохранённых показателей Garmin.':
                'There are no saved Garmin metrics in the database yet.',
            'Сохранить показатели': 'Save metrics',
            'Персональная аналитика нагрузки': 'Personal training-load insights',
            'Загрузка данных анализа...': 'Loading analysis...',
            'Анализ тренировочных данных...': 'Analyzing training data...',
            'Данные анализа отсутствуют.': 'No analysis data available.',
            'Нагрузка не определена': 'Training load is unavailable',
            'Рекомендации сформированы на основе текущих данных.':
                'Recommendations are based on the current data.',
            'Состояние: Анализ тренировочной нагрузки завершен.':
                'Status: Training load analysis completed.',
            'Анализ...': 'Analyzing...',
            'Открыть чат с AI-Коучем': 'Open AI Coach chat',
            'Быстрые действия': 'Quick actions',
            'Добавить тренировку': 'Add workout',
            'Синхронизация с Garmin': 'Sync with Garmin',
            'Профиль/Настройки': 'Profile / Settings',
            'Профиль и цели': 'Profile / Settings',
            'Дневник активности': 'Activity diary',
            'Неделя': 'Week',
            'Месяц': 'Month',
            'Год': 'Year',
            'Детали за день': 'Daily details',
            'Название': 'Name',
            'Вид тренировки': 'Workout type',
            'Силовая': 'Strength',
            'Бег': 'Running',
            'Велоспорт': 'Cycling',
            'Плавание': 'Swimming',
            'Бокс / единоборства': 'Boxing / martial arts',
            'Другое': 'Other',
            'Статус': 'Status',
            'Выполнена': 'Completed',
            'Запланирована': 'Planned',
            'Дата и время': 'Date and time',
            'Длительность, минуты': 'Duration, minutes',
            'Расстояние, км': 'Distance, km',
            'Средний пульс': 'Average heart rate',
            'Максимальный пульс': 'Maximum heart rate',
            'Субъективная нагрузка (0–10)': 'Perceived exertion (0–10)',
            'Заметки': 'Notes',
            'Сохранить тренировку': 'Save workout',
            'Профиль спортсмена': 'Athlete profile',
            'Подключения': 'Connections',
            'Язык интерфейса': 'Interface language',
            'Часовой пояс аккаунта': 'Account time zone',
            'Используется для расписания Garmin, дат и времени в приложении.':
                'Used for Garmin schedules and dates and times in the app.',
            'Расписание использует часовой пояс аккаунта.':
                'The schedule uses your account time zone.',
            'Русский': 'Russian',
            'Українська': 'Ukrainian',
            'Личные данные': 'Personal details',
            'Дата рождения': 'Date of birth',
            'Нужна для расчёта возраста и персонализации плана.':
                'Used to calculate your age and personalize your plan.',
            'Возраст': 'Age',
            'Пол': 'Sex',
            'Женский': 'Female',
            'Мужской': 'Male',
            'Возрастная группа': 'Age group',
            'Рост, см': 'Height, cm',
            'Вес, кг': 'Weight, kg',
            'История веса': 'Weight history',
            'Добавить измерение': 'Add measurement',
            'Пока нет корректных датированных измерений веса.':
                'There are no valid dated weight measurements yet.',
            'Перейти к началу диалога': 'Jump to the beginning of the conversation',
            'Перейти к последнему сообщению': 'Jump to the latest message',
            'Войдите, чтобы получить рекомендации AI-коуча.':
                'Log in to get AI Coach recommendations.',
            'Не удалось загрузить рекомендации AI-коуча.':
                'Could not load AI Coach recommendations.',
            'Требуется авторизация': 'Authentication required',
            'Спорт и подготовка': 'Sport and training',
            'Основной вид спорта': 'Primary sport',
            'Уровень подготовки': 'Training level',
            'Выберите уровень': 'Select a level',
            'Начальный': 'Beginner',
            'Любительский': 'Recreational',
            'Средний': 'Intermediate',
            'Продвинутый': 'Advanced',
            'Соревновательный': 'Competitive',
            'Профессиональный': 'Professional',
            'Указать свой вариант': 'Enter a custom level',
            'Опыт и тренировочный режим': 'Experience and training routine',
            'Заполните сразу все подходящие поля — необязательные можно оставить пустыми.':
                'Complete any fields that apply; optional fields can be left blank.',
            'Стаж в основном виде спорта, лет': 'Years in primary sport',
            'Тренировок в неделю': 'Workouts per week',
            'Соревновательный опыт': 'Competition experience',
            'Другие виды спорта': 'Other sports',
            'Показатели и планы': 'Metrics and plans',
            'Физиологические и спортивные показатели': 'Fitness and performance metrics',
            'Заполните известные показатели. Если не знаете значение — оставьте поле пустым.':
                'Enter metrics you know. Leave unknown values blank.',
            'VO₂ max, мл/кг/мин': 'VO₂ max, ml/kg/min',
            'Пульс в покое, уд/мин': 'Resting heart rate, bpm',
            'Максимальный пульс, уд/мин': 'Maximum heart rate, bpm',
            'Пороговый пульс, уд/мин': 'Threshold heart rate, bpm',
            'Темп на пороге, сек/км': 'Threshold pace, sec/km',
            'Процент жира, %': 'Body fat, %',
            'Основная цель': 'Primary goal',
            'Основная тренировочная цель': 'Primary training goal',
            'Опишите результат, к которому хотите прийти.': 'Describe the result you want to achieve.',
            'Дополнительные цели': 'Additional goals',
            'Можно заполнить несколько полей для одной или нескольких целей.':
                'Complete any fields that apply to one or more goals.',
            'Соревнование или событие': 'Race or event',
            'Планируемая дата': 'Target date',
            'Целевая дистанция, км': 'Target distance, km',
            'Желаемое время или результат': 'Target time or result',
            'Промежуточные цели': 'Milestones',
            'Предпочтения': 'Preferences',
            'Укажите удобные дни и время, длительность и предпочитаемые занятия.':
                'Set preferred days, times, duration, and activities.',
            'Удобные дни': 'Preferred days',
            'Удобное время': 'Preferred time',
            'Желаемая длительность, мин': 'Preferred duration, min',
            'Предпочитаемые тренировки': 'Preferred workouts',
            'Расписание и ограничения': 'Schedule and constraints',
            'Укажите доступность и ограничения, чтобы план учитывал ваш график.':
                'Set your availability and constraints so your plan fits your schedule.',
            'Недоступные дни': 'Unavailable days',
            'Максимум тренировок в неделю': 'Maximum workouts per week',
            'Максимальная длительность, мин': 'Maximum duration, min',
            'Доступное оборудование': 'Available equipment',
            'Другие ограничения': 'Other constraints',
            'Восстановление': 'Recovery',
            'Эти сведения помогут учитывать самочувствие при планировании нагрузки.':
                'This information helps account for wellbeing when planning training.',
            'Средний сон, ч за ночь': 'Average sleep, hours per night',
            'Уровень стресса, из 10': 'Stress level, out of 10',
            'Травмы или ограничения по здоровью': 'Injuries or health limitations',
            'Самочувствие после тренировок': 'How you feel after workouts',
            'Дополнительные заметки': 'Additional notes',
            'Сохранить профиль': 'Save profile',
            'Аккаунт': 'Account',
            'Вход выполнен как': 'Signed in as',
            'Текущий пароль': 'Current password',
            'Новый пароль': 'New password',
            'Не менее 12 символов. Текущий пароль потребуется подтвердить.':
                'At least 12 characters. You will need to confirm your current password.',
            'Изменить пароль': 'Change password',
            'Удаление аккаунта': 'Delete account',
            'Аккаунт и все связанные данные, включая тренировки, профиль, историю Garmin и подключения, будут удалены без возможности восстановления.':
                'Your account and all associated data, including workouts, profile, Garmin history, and connections, will be permanently deleted.',
            'Подтвердите текущим паролем': 'Confirm with your current password',
            'Удалить аккаунт и все данные': 'Delete account and all data',
            'Проверка подключения...': 'Checking connection...',
            'Gemini API Key': 'Gemini API key',
            'Ключ не отображается после сохранения и хранится в зашифрованном виде.':
                'The key is never shown after saving and is stored encrypted.',
            'Сохранить ключ': 'Save key',
            'Удалить ключ': 'Delete key',
            'Учётные данные привязаны к вашему аккаунту и хранятся в зашифрованном виде.':
                'Credentials are linked to your account and stored encrypted.',
            'Сохранить данные': 'Save credentials',
            'Удалить данные': 'Delete credentials',
            'Автоматическая синхронизация с Garmin': 'Automatic Garmin sync',
            'Первое время': 'First time',
            'Второе время': 'Second time',
            'Сначала сохраните данные Garmin Connect.': 'Save Garmin Connect credentials first.',
            'Сохранить расписание': 'Save schedule',
            'Секреты можно отправлять только через HTTPS. Для локальной разработки разрешён localhost.':
                'Secrets can only be sent over HTTPS. Localhost is allowed for development.',
            'Вход': 'Log in',
            'Регистрация': 'Sign up',
            'Пароль': 'Password',
            'Имя атлета': 'Athlete name',
            'Пароль (минимум 12 символов)': 'Password (at least 12 characters)',
            'Минимум 12 символов': 'At least 12 characters',
            'Создать аккаунт': 'Create account',
            'На главную': 'Home',
            'Последняя активность': 'Latest activity',
            'Подробная информация о последней тренировке Garmin Connect':
                'Details about your latest Garmin Connect workout',
            'Загрузка данных активности...': 'Loading activity data...',
            'Последняя тренировка': 'Latest workout',
            'Редактировать тренировку': 'Edit workout',
            'Редактирование тренировки': 'Edit workout',
            'Время окончания': 'End time',
            'Длительность, часы': 'Duration, hours',
            'Расстояние, метров': 'Distance, meters',
            'Калории': 'Calories',
            'Средняя скорость, м/с': 'Average speed, m/s',
            'Максимальная скорость, м/с': 'Maximum speed, m/s',
            'Средний темп, секунд/км': 'Average pace, sec/km',
            'Набор высоты, метров': 'Elevation gain, meters',
            'Потеря высоты, метров': 'Elevation loss, meters',
            'Интенсивность': 'Intensity',
            'Описание': 'Description',
            'Сохранить': 'Save',
            'Отмена': 'Cancel',
            'Основные показатели': 'Key metrics',
            'Длительность': 'Duration',
            'Расстояние': 'Distance',
            'Средний темп': 'Average pace',
            'Частота сердечных сокращений': 'Heart rate',
            'Скорость': 'Speed',
            'Средняя скорость': 'Average speed',
            'Максимальная скорость': 'Maximum speed',
            'Рельеф': 'Elevation',
            'Набор высоты': 'Elevation gain',
            'Потеря высоты': 'Elevation loss',
            'Эффект тренировки': 'Training effect',
            'Аэробный эффект': 'Aerobic effect',
            'Анаэробный эффект': 'Anaerobic effect',
            'Высота': 'Elevation',
            'Минимальная': 'Minimum',
            'Максимальная': 'Maximum',
            'Средняя': 'Average',
            'Температура': 'Temperature',
            'Время в зонах ЧСС': 'Time in heart rate zones',
            'Нет данных о зонах ЧСС': 'No heart rate zone data',
            'Силовая тренировка': 'Strength workout',
            'Дополнительная информация': 'Additional information',
            'Статус:': 'Status:',
            'Интенсивность:': 'Intensity:',
            'Субъективная нагрузка:': 'Perceived exertion:',
            'Время окончания:': 'End time:',
            'ID активности Garmin:': 'Garmin activity ID:',
            'Запись создана:': 'Record created:',
            'Последнее обновление:': 'Last updated:',
            '← Дневник': '← Activity diary',
            'Персональный тренер с учётом профиля и тренировочной истории':
                'A personal coach that considers your profile and training history',
            'Новый диалог': 'New conversation',
            'Диалоги': 'Conversations',
            'Загрузка диалогов…': 'Loading conversations…',
            'Загрузить предыдущие сообщения': 'Load older messages',
            'Сообщение AI-тренеру': 'Message the AI Coach',
            'Отправить': 'Send',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах':
                'AI Coach does not replace a doctor. For pain, injury, or concerning symptoms',
            '                    обратитесь к медицинскому специалисту.':
                '                    consult a medical professional.',
            'Пн': 'Mon',
            'Вт': 'Tue',
            'Ср': 'Wed',
            'Чт': 'Thu',
            'Пт': 'Fri',
            'Сб': 'Sat',
            'Вс': 'Sun',
            'Не настроено': 'Not configured',
            'Garmin подключён': 'Garmin connected',
            'Данные сохранены, синхронизация не выполнена':
                'Credentials saved; sync has not run',
            'Учётные данные сохранены': 'Credentials saved',
            'График истории веса': 'Weight history chart',
            'Дата измерения': 'Measurement date',
            'Сохранить измерение': 'Save measurement',
            'Укажите дату и положительный вес.':
                'Enter a date and a positive weight.',
            'Стаж должен быть числом не меньше нуля.':
                'Experience must be a number greater than or equal to zero.',
            'Укажите от 1 до 21 тренировки в неделю.':
                'Enter between 1 and 21 workouts per week.',
            'Не удалось проверить подключение.': 'Could not check the connection.',
            'Не удалось загрузить расписание Garmin.':
                'Could not load the Garmin schedule.',
            'Сохранение профиля...': 'Saving profile...',
            'Не удалось сохранить профиль.': 'Could not save the profile.',
            'Для отправки ключа откройте приложение через HTTPS.':
                'Open the app over HTTPS to send the key.',
            'Введите Gemini API Key.': 'Enter your Gemini API key.',
            'Сохранение ключа...': 'Saving key...',
            'Ключ сохранён.': 'Key saved.',
            'Не удалось сохранить ключ.': 'Could not save the key.',
            'Для отправки учётных данных откройте приложение через HTTPS.':
                'Open the app over HTTPS to send credentials.',
            'Введите Garmin Email и Password.':
                'Enter your Garmin email and password.',
            'Сохранение данных...': 'Saving credentials...',
            'Данные Garmin сохранены.': 'Garmin credentials saved.',
            'Не удалось сохранить данные Garmin.':
                'Could not save Garmin credentials.',
            'Укажите два разных времени синхронизации.':
                'Choose two different sync times.',
            'Сохранение расписания...': 'Saving schedule...',
            'Расписание Garmin сохранено.': 'Garmin schedule saved.',
            'Для изменения учётных данных откройте приложение через HTTPS.':
                'Open the app over HTTPS to change credentials.',
            'Удаление данных...': 'Deleting credentials...',
            'Ключ удалён.': 'Key deleted.',
            'Данные Garmin удалены.': 'Garmin credentials deleted.',
            'Не удалось удалить учётные данные.':
                'Could not delete the credentials.',
            'Для изменения пароля откройте приложение через HTTPS.':
                'Open the app over HTTPS to change your password.',
            'Новый пароль должен содержать не менее 12 символов.':
                'The new password must be at least 12 characters.',
            'Обновление пароля...': 'Updating password...',
            'Пароль изменён.': 'Password changed.',
            'Не удалось изменить пароль.': 'Could not change the password.',
            'Для удаления аккаунта откройте приложение через HTTPS.':
                'Open the app over HTTPS to delete your account.',
            'Введите текущий пароль для подтверждения.':
                'Enter your current password to confirm.',
            'Удалить аккаунт и ВСЕ связанные данные без возможности восстановления?':
                'Delete your account and ALL associated data permanently?',
            'Удаление аккаунта...': 'Deleting account...',
            'Аккаунт и связанные данные удалены.':
                'The account and associated data have been deleted.',
            'Не удалось удалить аккаунт.': 'Could not delete the account.',
            'Войдите, чтобы управлять профилем и подключениями.':
                'Log in to manage your profile and connections.',
            'Сохранение тренировки...': 'Saving workout...',
            'Тренировка сохранена.': 'Workout saved.',
            'Сервер вернул некорректный список тренировок.':
                'The server returned an invalid workout list.',
            'Не удалось загрузить тренировки. Попробуйте обновить страницу.':
                'Could not load workouts. Try refreshing the page.',
            'На эту дату тренировок нет.': 'There are no workouts for this date.',
            'Войдите, чтобы сохранять самочувствие.':
                'Log in to save wellbeing metrics.',
            'Не удалось загрузить показатели.': 'Could not load the metrics.',
            'Сохранение...': 'Saving...',
            'Показатели сохранены.': 'Metrics saved.',
            'Не удалось сохранить показатели.': 'Could not save the metrics.',
            'Войдите, чтобы загрузить показатели Garmin.':
                'Log in to load Garmin metrics.',
            'шагов': 'steps',
            'Последние данные Garmin Connect загружены':
                'The latest Garmin Connect data was loaded',
            'Последние данные Garmin Connect отсутствуют':
                'No recent Garmin Connect data is available',
            'Не удалось загрузить последние показатели Garmin Connect.':
                'Could not load the latest Garmin Connect metrics.',
            'Ошибка при загрузке анализа': 'Error loading the analysis',
            'Войдите, чтобы синхронизировать Garmin.':
                'Log in to sync Garmin.',
            'Синхронизация...': 'Syncing...',
            'Выполняется синхронизация Garmin...': 'Garmin sync is in progress...',
            'Синхронизация уже выполняется.': 'A sync is already in progress.',
            'Garmin: синхронизация завершена': 'Garmin: sync complete',
            'Garmin: синхронизация завершена частично':
                'Garmin: sync partially complete',
            'Garmin: ошибка синхронизации': 'Garmin: sync error',
            'Выбранное местное время не существует в этом часовом поясе.':
                'The selected local time does not exist in this time zone.',
            'Общее число подходов': 'Total sets',
            'Периоды отдыха': 'Rest periods',
            'Общее число повторений': 'Total repetitions',
            'Время выполнения подходов': 'Set duration',
            'Общее время отдыха': 'Total rest time',
            'Среднее время подхода': 'Average set duration',
            'Garmin Connect не предоставил данные подходов для этой тренировки.':
                'Garmin Connect did not provide set data for this workout.',
            'Запись Garmin': 'Garmin record',
            'Тип записи': 'Record type',
            'Повторения': 'Repetitions',
            'Категория': 'Category',
            'Группа упражнений': 'Exercise group',
            'Активность Garmin': 'Garmin activity',
            'Числовые показатели должны быть неотрицательными.':
                'Numeric values must be non-negative.',
            'Минуты должны быть в диапазоне от 0 до 59.':
                'Minutes must be between 0 and 59.',
            'Подробная информация о тренировке': 'Workout details',
            'Сессия истекла. Войдите снова, чтобы продолжить.':
                'Your session expired. Log in again to continue.',
            'Не удалось выполнить запрос. Попробуйте позже.':
                'The request failed. Please try again later.',
            'Не удалось проверить состояние синхронизации Garmin.':
                'Could not check Garmin sync status.',
            'Состояние синхронизации потеряно. Проверьте Runtime Logs сервера.':
                'Sync status was lost. Check the server runtime logs.',
            'Загрузка подробностей тренировок...': 'Loading workout details...',
            'Синхронизация Garmin...': 'Syncing Garmin...',
            'Синхронизация Garmin ожидает запуска...': 'Garmin sync is queued...',
            'Изменения сохранены.': 'Changes saved.',
            'Не удалось сохранить тренировку.': 'Could not save workout.',
            'Некорректный идентификатор тренировки.': 'Invalid workout ID.',
            'Ошибка загрузки активности.': 'Could not load activity.',
            'Упражнение': 'Exercise',
            'Данные подхода отсутствуют': 'No set details available',
            'Нагрузка': 'Training load',
            'день': 'day',
            'дня': 'days',
            'дней': 'days',
            'Sport Diary App — Главная': 'Sport Diary — Home',
            'Sport Diary — Последняя активность': 'Sport Diary — Latest activity',
            'Тренировка': 'Workout',
            'Добавлено вручную': 'Added manually',
            'Подробная информация': 'View details',
            'Время': 'Time',
            'Вид': 'Type',
            'Не удалось получить данные активности.': 'Could not load activity data.',
            'Сохранённые активности Garmin не найдены.': 'No saved Garmin activities found.',
            'Тренировка не найдена или недоступна.': 'Workout not found or unavailable.',
            'Войдите в аккаунт, чтобы открыть AI Coach.': 'Log in to access AI Coach.',
            'Создайте диалог и задайте вопрос AI-тренеру.':
                'Start a conversation and ask the AI Coach a question.',
            'Начните новый разговор.': 'Start a new conversation.',
            'Диалог удалён.': 'Conversation deleted.',
            'Загружаю историю…': 'Loading conversation…',
            'Сохранение изменений...': 'Saving changes...',
            'Сессия истекла. Войдите снова и повторите сохранение.':
                'Your session expired. Log in again and retry saving.',
            'Ошибка запроса': 'Request error',
            'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.':
                'Internal server error. Check database migrations and application logs.',
            'Статус Garmin:': 'Garmin status:',
            'Не удалось загрузить показатели Garmin.': 'Could not load Garmin metrics.',
            'Не указана': 'Not specified',
            'Не указан': 'Not specified',
            'Польза тренировки:': 'Training benefit:',
            'Обратитесь к медицинскому специалисту.': 'Consult a medical professional.',
            'обратитесь к медицинскому специалисту.': 'consult a medical professional.',
            'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.':
                'Internal server error. Check database migrations and application logs.',
            'Вы': 'You',
            'Удалить диалог': 'Delete conversation',
            'Загружаю историю…': 'Loading conversation…',
            'Начните новый разговор.': 'Start a new conversation.',
            'Диалог удалён.': 'Conversation deleted.',
            'AI Coach готовит ответ…': 'AI Coach is preparing a response…',
            'Войдите в аккаунт, чтобы управлять профилем и подключениями.':
                'Log in to manage your profile and connections.',
            'Изменить': 'Edit',
            'Проверьте формат даты и времени.': 'Check the date and time format.',
            'Данные ожидают загрузки при следующей синхронизации Garmin.':
                'Data will be loaded during the next Garmin sync.',
            'Не удалось получить данные. Повторите синхронизацию Garmin.':
                'Could not load data. Run Garmin sync again.',
            'Нет корректных данных о зонах ЧСС': 'No valid heart rate zone data',
            'Источник силовых данных': 'Strength data source',
            'Упражнения': 'Exercises',
            'Сохранение изменений...': 'Saving changes...',
            'Сессия истекла. Войдите снова и повторите сохранение.':
                'Your session expired. Log in again and retry saving.',
            'Данные тренировки из Дневника активности':
                'Workout data from the Activity Diary',
            'Сохранённые активности Garmin не найдены.': 'No saved Garmin activities found.',
            'Тренировка не найдена или недоступна.': 'Workout not found or unavailable.',
            'Неверный email или пароль.': 'Incorrect email or password.',
            'Ошибка входа.': 'Could not log in.',
            'Ошибка регистрации.': 'Could not sign up.',
            'Пользователь с таким email уже зарегистрирован.':
                'An account with this email already exists.',
            'Язык интерфейса сохранён.': 'Language preference saved.',
            'Профиль сохранён.': 'Profile saved.',
            'Загрузка профиля...': 'Loading profile...',
            'Не удалось загрузить профиль.': 'Could not load profile.',
            'Нет активности': 'No activity',
            'Нет данных': 'No data',
            'Добавлено вручную': 'Added manually',
            'Подробная информация': 'View details',
            'Время': 'Time',
            'Вид': 'Type',
            'Янв': 'Jan',
            'Фев': 'Feb',
            'Мар': 'Mar',
            'Апр': 'Apr',
            'Май': 'May',
            'Июн': 'Jun',
            'Июл': 'Jul',
            'Авг': 'Aug',
            'Сен': 'Sep',
            'Окт': 'Oct',
            'Ноя': 'Nov',
            'Дек': 'Dec',
            'Рассчитается автоматически': 'Calculated automatically',
            'Введите ваш основной вид спорта': 'Enter your primary sport',
            'Введите свой уровень подготовки': 'Enter your training level',
            'Например, 3': 'For example, 3',
            'Например, 4': 'For example, 4',
            'Например, участвовал в городских стартах': 'For example, local races',
            'Перечислите через запятую': 'Separate with commas',
            'Например, 48': 'For example, 48',
            'Например, пробежать полумарафон': 'For example, run a half marathon',
            'Например, Киевский полумарафон': 'For example, Kyiv Half Marathon',
            'Например, быстрее 2 часов': 'For example, under 2 hours',
            'Каждую цель укажите с новой строки': 'Enter each goal on a new line',
            'Например, пн, ср, сб': 'For example, Mon, Wed, Sat',
            'Например, утром или после 18:00': 'For example, mornings or after 6 pm',
            'Например, бег и силовые': 'For example, running and strength training',
            'Например, вт, чт': 'For example, Tue, Thu',
            'Например, гантели, велотренажёр': 'For example, dumbbells, exercise bike',
            'Укажите важные условия или ограничения': 'Enter important conditions or constraints',
            'Только то, что важно учитывать в тренировках': 'Only details relevant to training',
            'Например, обычно восстанавливаюсь за день': 'For example, I usually recover in one day',
            'Введите новый ключ для сохранения или замены': 'Enter a new key to save or replace it',
            'Введите email Garmin': 'Enter your Garmin email',
            'Введите пароль для сохранения или замены': 'Enter a password to save or replace it',
            'Иван Иванов': 'Alex Smith',
            'Выйти из аккаунта': 'Log out',
            'Обновить анализ': 'Refresh analysis',
            'Открыть подробности последней активности': 'Open latest activity details',
            'Закрыть': 'Close',
            'Разделы профиля': 'Profile sections',
            'График изменения веса': 'Weight history chart',
            'Свой уровень подготовки': 'Custom training level',
            'Понедельник': 'Monday',
            'Вторник': 'Tuesday',
            'Среда': 'Wednesday',
            'Четверг': 'Thursday',
            'Пятница': 'Friday',
            'Суббота': 'Saturday',
            'Воскресенье': 'Sunday',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах.':
                'AI Coach does not replace a doctor. For pain, injury, or concerning symptoms.',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах обратитесь к медицинскому специалисту.':
                'AI Coach does not replace a doctor. Consult a medical professional if you experience pain, injury, or concerning symptoms.',
            'Не указан': 'Not specified',
            'Польза тренировки:': 'Training benefit:',
            'Рассчитается автоматически': 'Calculated automatically',
            'Введите ваш основной вид спорта': 'Enter your primary sport',
            'Введите свой уровень подготовки': 'Enter your training level',
            'Например, 3': 'For example, 3',
            'Например, 4': 'For example, 4',
            'Например, участвовал в городских стартах': 'For example, local races',
            'Перечислите через запятую': 'Separate with commas',
            'Например, 48': 'For example, 48',
            'Например, пробежать полумарафон': 'For example, run a half marathon',
            'Например, Киевский полумарафон': 'For example, Kyiv Half Marathon',
            'Например, быстрее 2 часов': 'For example, under 2 hours',
            'Каждую цель укажите с новой строки': 'Enter each goal on a new line',
            'Например, пн, ср, сб': 'For example, Mon, Wed, Sat',
            'Например, утром или после 18:00': 'For example, mornings or after 6 pm',
            'Например, бег и силовые': 'For example, running and strength training',
            'Например, вт, чт': 'For example, Tue, Thu',
            'Например, гантели, велотренажёр': 'For example, dumbbells, exercise bike',
            'Укажите важные условия или ограничения': 'Enter important conditions or constraints',
            'Только то, что важно учитывать в тренировках': 'Only details relevant to training',
            'Например, обычно восстанавливаюсь за день': 'For example, I usually recover in one day',
            'Введите новый ключ для сохранения или замены': 'Enter a new key to save or replace it',
            'Введите email Garmin': 'Enter your Garmin email',
            'Введите пароль для сохранения или замены': 'Enter a password to save or replace it',
            'Иван Иванов': 'Alex Smith',
            'Выйти из аккаунта': 'Log out',
            'Обновить анализ': 'Refresh analysis',
            'Открыть подробности последней активности': 'Open latest activity details',
            'Закрыть': 'Close',
            'Разделы профиля': 'Profile sections',
            'График изменения веса': 'Weight history chart',
            'Свой уровень подготовки': 'Custom training level',
            'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.':
                'Internal server error. Check database migrations and application logs.',
            'Не удалось получить данные активности.': 'Could not load activity data.',
            'Пользователь с таким email уже зарегистрирован.':
                'An account with this email already exists.',
            'Требуется авторизация.': 'Authentication is required.',
            'Сессия недействительна или истекла.': 'Your session is invalid or has expired.',
            'Пользователь сессии не найден.': 'Session user was not found.',
            'CSRF-проверка не пройдена.': 'CSRF verification failed.',
            'Передача учётных данных разрешена только по HTTPS.':
                'Credentials can only be sent over HTTPS.',
            'Текущий пароль указан неверно.': 'The current password is incorrect.',
            'Не удалось безопасно обновить пароль.': 'Could not securely update the password.',
            'Не удалось безопасно удалить данные аккаунта.':
                'Could not securely delete account data.',
            'Сначала настройте Gemini API Key в разделе подключений.':
                'Configure your Gemini API key in Connections first.',
            'Gemini временно недоступен.': 'Gemini is temporarily unavailable.',
            'Диалог не найден.': 'Conversation not found.',
            'limit должен быть от 1 до 200.': 'Limit must be between 1 and 200.',
            'Не удалось получить ответ AI-тренера. Ваше сообщение сохранено; попробуйте отправить его ещё раз.':
                'Could not get a reply from AI Coach. Your message was saved; please try again.',
            'Не удалось выполнить AI-анализ. Попробуйте позже.':
                'Could not complete the AI analysis. Please try again later.',
            'Не удалось получить показатели Garmin из базы данных.':
                'Could not retrieve Garmin metrics from the database.',
            'Сначала сохраните данные Garmin Connect в настройках профиля.':
                'Save your Garmin Connect credentials in Profile / Settings first.',
            'Не удалось выполнить синхронизацию Garmin.': 'Could not sync Garmin data.',
            'Пакетная обработка используется только в Vercel.':
                'Batched processing is only available on Vercel.',
            'Не удалось синхронизировать данные сна Garmin.':
                'Could not sync Garmin sleep data.',
            'Защищённое хранилище Garmin временно недоступно.':
                'Garmin secure storage is temporarily unavailable.',
            'Не удалось безопасно обновить данные Garmin.':
                'Could not securely update Garmin credentials.',
            'Не удалось безопасно сохранить данные Garmin.':
                'Could not securely save Garmin credentials.',
            'Время автоматической синхронизации должно различаться.':
                'Automatic sync times must be different.',
            'Сначала сохраните данные Garmin Connect.': 'Save Garmin Connect credentials first.',
            'Не удалось сохранить расписание Garmin.': 'Could not save the Garmin schedule.',
            'Не удалось безопасно удалить сохранённые данные Garmin.':
                'Could not securely delete saved Garmin credentials.',
            'Ручной источник данных отключён.': 'Manual data entry is disabled.',
            'Заполните хотя бы один показатель.': 'Enter at least one metric.',
            'Напишите о тренировке, самочувствии или цели…':
                'Ask about a workout, your wellbeing, or a goal…',
            'История диалогов': 'Conversation history',
            'Диалог с AI-тренером': 'AI Coach conversation',
            'Сохранить': 'Save',
            'Закрыть': 'Close',
            'Автоматическая синхронизация с Garmin': 'Automatic Garmin sync'
        },
        uk: {
            'Привет,': 'Вітаю,',
            'Атлет': 'Атлет',
            '0 дней': '0 днів',
            'Выйти': 'Вийти',
            'Войти': 'Увійти',
            'Данные Garmin Connect': 'Дані Garmin Connect',
            '(необязательно)': '(необов’язково)',
            'Шаги': 'Кроки',
            'Загрузка...': 'Завантаження...',
            'Калории': 'Калорії',
            'Общие:': 'Усього:',
            'Активные:': 'Активні:',
            'Базальные:': 'У стані спокою:',
            'Пульс': 'Пульс',
            'Покой:': 'У спокої:',
            'Мин:': 'Мін:',
            'Макс:': 'Макс:',
            'Стресс': 'Стрес',
            'Средний уровень:': 'Середній рівень:',
            'Сон': 'Сон',
            'Общий:': 'Загалом:',
            'Глубокий:': 'Глибокий:',
            'Лёгкий:': 'Легкий:',
            'Быстрый сон:': 'Швидкий сон:',
            'Бодрствование:': 'Пробудження:',
            'Последняя активность': 'Остання активність',
            'Дата и время неизвестны': 'Дата й час невідомі',
            'Длительность неизвестна': 'Тривалість невідома',
            'Подробнее →': 'Детальніше →',
            'Загрузка данных устройства...': 'Завантаження даних пристрою...',
            'Время получения неизвестно': 'Час оновлення невідомий',
            'Самочувствие и восстановление': 'Самопочуття та відновлення',
            'Заполняйте только те показатели, которые хотите отслеживать. Устройства не обязательны.':
                'Заповнюйте лише показники, які хочете відстежувати. Пристрій не обов’язковий.',
            'Дата записи': 'Дата запису',
            'Продолжительность, часов': 'Тривалість, годин',
            'Качество сна': 'Якість сну',
            'Не указано': 'Не вказано',
            '1 — очень плохое': '1 — дуже погана',
            '2 — плохое': '2 — погана',
            '3 — среднее': '3 — середня',
            '4 — хорошее': '4 — добра',
            '5 — отличное': '5 — відмінна',
            'Заснул': 'Заснув(-ла)',
            'Проснулся': 'Прокинувся(-лася)',
            'Самочувствие (оценка 1–10)': 'Самопочуття (оцінка 1–10)',
            'Общая готовность': 'Загальна готовність',
            'Усталость': 'Втома',
            'Мышечная боль': 'Біль у м’язах',
            'Дополнительные показатели (необязательно)': 'Додаткові показники (необов’язково)',
            'ЧСС покоя, уд/мин': 'Пульс у спокої, уд/хв',
            'HRV, мс': 'HRV, мс',
            'Стресс, баллы': 'Стрес, бали',
            'SpO₂, %': 'SpO₂, %',
            'Температура тела, °C': 'Температура тіла, °C',
            'Калории, ккал': 'Калорії, ккал',
            'Дистанция, км': 'Відстань, км',
            'Активное время, минут': 'Час активності, хвилин',
            'Источник заполненных значений: ручной ввод': 'Джерело заповнених значень: вручну',
            'На эту дату показателей нет. Источник новых значений: ручной ввод.':
                'На цю дату показників немає. Джерело нових значень: ручне введення.',
            'Последние дневные показатели Garmin загружены из локальной базы.':
                'Останні добові показники Garmin завантажено з локальної бази.',
            'Дневные показатели Garmin пока недоступны. Показаны последние сохранённые данные.':
                'Добові показники Garmin поки недоступні. Показано останні збережені дані.',
            'В базе данных пока нет сохранённых показателей Garmin.':
                'У базі даних ще немає збережених показників Garmin.',
            'Сохранить показатели': 'Зберегти показники',
            'Персональная аналитика нагрузки': 'Персональна аналітика навантаження',
            'Загрузка данных анализа...': 'Завантаження даних аналізу...',
            'Анализ тренировочных данных...': 'Аналіз тренувальних даних...',
            'Данные анализа отсутствуют.': 'Дані аналізу відсутні.',
            'Нагрузка не определена': 'Навантаження не визначено',
            'Рекомендации сформированы на основе текущих данных.':
                'Рекомендації сформовано на основі поточних даних.',
            'Состояние: Анализ тренировочной нагрузки завершен.':
                'Стан: Аналіз тренувального навантаження завершено.',
            'Анализ...': 'Аналіз...',
            'Открыть чат с AI-Коучем': 'Відкрити чат з AI Coach',
            'Быстрые действия': 'Швидкі дії',
            'Добавить тренировку': 'Додати тренування',
            'Синхронизация с Garmin': 'Синхронізація з Garmin',
            'Профиль/Настройки': 'Профіль / Налаштування',
            'Профиль и цели': 'Профіль / Налаштування',
            'Дневник активности': 'Щоденник активності',
            'Неделя': 'Тиждень',
            'Месяц': 'Місяць',
            'Год': 'Рік',
            'Детали за день': 'Деталі за день',
            'Название': 'Назва',
            'Вид тренировки': 'Тип тренування',
            'Силовая': 'Силове',
            'Бег': 'Біг',
            'Велоспорт': 'Велоспорт',
            'Плавание': 'Плавання',
            'Бокс / единоборства': 'Бокс / єдиноборства',
            'Другое': 'Інше',
            'Статус': 'Статус',
            'Выполнена': 'Виконано',
            'Запланирована': 'Заплановано',
            'Дата и время': 'Дата й час',
            'Длительность, минуты': 'Тривалість, хвилини',
            'Расстояние, км': 'Відстань, км',
            'Средний пульс': 'Середній пульс',
            'Максимальный пульс': 'Максимальний пульс',
            'Субъективная нагрузка (0–10)': 'Суб’єктивне навантаження (0–10)',
            'Заметки': 'Нотатки',
            'Сохранить тренировку': 'Зберегти тренування',
            'Профиль спортсмена': 'Профіль спортсмена',
            'Подключения': 'Підключення',
            'Язык интерфейса': 'Мова інтерфейсу',
            'Часовой пояс аккаунта': 'Часовий пояс облікового запису',
            'Используется для расписания Garmin, дат и времени в приложении.':
                'Використовується для розкладу Garmin, дат і часу в застосунку.',
            'Расписание использует часовой пояс аккаунта.':
                'Розклад використовує часовий пояс облікового запису.',
            'Русский': 'Російська',
            'Українська': 'Українська',
            'Личные данные': 'Особисті дані',
            'Дата рождения': 'Дата народження',
            'Нужна для расчёта возраста и персонализации плана.':
                'Потрібна для розрахунку віку та персоналізації плану.',
            'Возраст': 'Вік',
            'Пол': 'Стать',
            'Женский': 'Жіноча',
            'Мужской': 'Чоловіча',
            'Возрастная группа': 'Вікова група',
            'Рост, см': 'Зріст, см',
            'Вес, кг': 'Вага, кг',
            'История веса': 'Історія ваги',
            'Добавить измерение': 'Додати вимірювання',
            'Пока нет корректных датированных измерений веса.':
                'Поки немає коректних датованих вимірювань ваги.',
            'Перейти к началу диалога': 'Перейти до початку діалогу',
            'Перейти к последнему сообщению': 'Перейти до останнього повідомлення',
            'Войдите, чтобы получить рекомендации AI-коуча.':
                'Увійдіть, щоб отримати рекомендації AI-коуча.',
            'Не удалось загрузить рекомендации AI-коуча.':
                'Не вдалося завантажити рекомендації AI-коуча.',
            'Требуется авторизация': 'Потрібна авторизація',
            'Спорт и подготовка': 'Спорт і підготовка',
            'Основной вид спорта': 'Основний вид спорту',
            'Уровень подготовки': 'Рівень підготовки',
            'Выберите уровень': 'Оберіть рівень',
            'Начальный': 'Початковий',
            'Любительский': 'Любительський',
            'Средний': 'Середній',
            'Продвинутый': 'Просунутий',
            'Соревновательный': 'Змагальний',
            'Профессиональный': 'Професійний',
            'Указать свой вариант': 'Вказати власний варіант',
            'Опыт и тренировочный режим': 'Досвід і режим тренувань',
            'Заполните сразу все подходящие поля — необязательные можно оставить пустыми.':
                'Заповніть відповідні поля — необов’язкові можна залишити порожніми.',
            'Стаж в основном виде спорта, лет': 'Стаж в основному виді спорту, років',
            'Тренировок в неделю': 'Тренувань на тиждень',
            'Соревновательный опыт': 'Змагальний досвід',
            'Другие виды спорта': 'Інші види спорту',
            'Показатели и планы': 'Показники та плани',
            'Физиологические и спортивные показатели': 'Фізіологічні та спортивні показники',
            'Заполните известные показатели. Если не знаете значение — оставьте поле пустым.':
                'Вкажіть відомі показники. Якщо значення невідоме — залиште поле порожнім.',
            'VO₂ max, мл/кг/мин': 'VO₂ max, мл/кг/хв',
            'Пульс в покое, уд/мин': 'Пульс у спокої, уд/хв',
            'Максимальный пульс, уд/мин': 'Максимальний пульс, уд/хв',
            'Пороговый пульс, уд/мин': 'Пороговий пульс, уд/хв',
            'Темп на пороге, сек/км': 'Темп на порозі, с/км',
            'Процент жира, %': 'Відсоток жиру, %',
            'Основная цель': 'Основна ціль',
            'Основная тренировочная цель': 'Основна тренувальна ціль',
            'Опишите результат, к которому хотите прийти.': 'Опишіть результат, якого хочете досягти.',
            'Дополнительные цели': 'Додаткові цілі',
            'Можно заполнить несколько полей для одной или нескольких целей.':
                'Можна заповнити кілька полів для однієї чи кількох цілей.',
            'Соревнование или событие': 'Змагання або подія',
            'Планируемая дата': 'Запланована дата',
            'Целевая дистанция, км': 'Цільова дистанція, км',
            'Желаемое время или результат': 'Бажаний час або результат',
            'Промежуточные цели': 'Проміжні цілі',
            'Предпочтения': 'Вподобання',
            'Укажите удобные дни и время, длительность и предпочитаемые занятия.':
                'Вкажіть зручні дні й час, тривалість і бажані заняття.',
            'Удобные дни': 'Зручні дні',
            'Удобное время': 'Зручний час',
            'Желаемая длительность, мин': 'Бажана тривалість, хв',
            'Предпочитаемые тренировки': 'Бажані тренування',
            'Расписание и ограничения': 'Розклад та обмеження',
            'Укажите доступность и ограничения, чтобы план учитывал ваш график.':
                'Вкажіть доступність та обмеження, щоб план враховував ваш графік.',
            'Недоступные дни': 'Недоступні дні',
            'Максимум тренировок в неделю': 'Максимум тренувань на тиждень',
            'Максимальная длительность, мин': 'Максимальна тривалість, хв',
            'Доступное оборудование': 'Доступне обладнання',
            'Другие ограничения': 'Інші обмеження',
            'Восстановление': 'Відновлення',
            'Эти сведения помогут учитывать самочувствие при планировании нагрузки.':
                'Ці дані допоможуть враховувати самопочуття під час планування навантаження.',
            'Средний сон, ч за ночь': 'Середній сон, год за ніч',
            'Уровень стресса, из 10': 'Рівень стресу, з 10',
            'Травмы или ограничения по здоровью': 'Травми або обмеження за станом здоров’я',
            'Самочувствие после тренировок': 'Самопочуття після тренувань',
            'Дополнительные заметки': 'Додаткові нотатки',
            'Сохранить профиль': 'Зберегти профіль',
            'Аккаунт': 'Обліковий запис',
            'Вход выполнен как': 'Ви увійшли як',
            'Текущий пароль': 'Поточний пароль',
            'Новый пароль': 'Новий пароль',
            'Не менее 12 символов. Текущий пароль потребуется подтвердить.':
                'Щонайменше 12 символів. Потрібно підтвердити поточний пароль.',
            'Изменить пароль': 'Змінити пароль',
            'Удаление аккаунта': 'Видалення облікового запису',
            'Аккаунт и все связанные данные, включая тренировки, профиль, историю Garmin и подключения, будут удалены без возможности восстановления.':
                'Обліковий запис і всі пов’язані дані, зокрема тренування, профіль, історія Garmin і підключення, буде видалено без можливості відновлення.',
            'Подтвердите текущим паролем': 'Підтвердьте поточним паролем',
            'Удалить аккаунт и все данные': 'Видалити обліковий запис і всі дані',
            'Проверка подключения...': 'Перевірка підключення...',
            'Gemini API Key': 'Ключ Gemini API',
            'Ключ не отображается после сохранения и хранится в зашифрованном виде.':
                'Ключ не відображається після збереження та зберігається в зашифрованому вигляді.',
            'Сохранить ключ': 'Зберегти ключ',
            'Удалить ключ': 'Видалити ключ',
            'Учётные данные привязаны к вашему аккаунту и хранятся в зашифрованном виде.':
                'Облікові дані прив’язані до вашого облікового запису та зберігаються в зашифрованому вигляді.',
            'Сохранить данные': 'Зберегти дані',
            'Удалить данные': 'Видалити дані',
            'Автоматическая синхронизация с Garmin': 'Автоматична синхронізація з Garmin',
            'Первое время': 'Перший час',
            'Второе время': 'Другий час',
            'Сначала сохраните данные Garmin Connect.': 'Спочатку збережіть дані Garmin Connect.',
            'Сохранить расписание': 'Зберегти розклад',
            'Секреты можно отправлять только через HTTPS. Для локальной разработки разрешён localhost.':
                'Секрети можна надсилати лише через HTTPS. Для локальної розробки дозволено localhost.',
            'Вход': 'Вхід',
            'Регистрация': 'Реєстрація',
            'Пароль': 'Пароль',
            'Имя атлета': 'Ім’я атлета',
            'Пароль (минимум 12 символов)': 'Пароль (щонайменше 12 символів)',
            'Минимум 12 символов': 'Щонайменше 12 символів',
            'Создать аккаунт': 'Створити обліковий запис',
            'На главную': 'На головну',
            'Последняя активность': 'Остання активність',
            'Подробная информация о последней тренировке Garmin Connect':
                'Докладна інформація про останнє тренування Garmin Connect',
            'Загрузка данных активности...': 'Завантаження даних активності...',
            'Последняя тренировка': 'Останнє тренування',
            'Редактировать тренировку': 'Редагувати тренування',
            'Редактирование тренировки': 'Редагування тренування',
            'Время окончания': 'Час завершення',
            'Длительность, часы': 'Тривалість, години',
            'Расстояние, метров': 'Відстань, метрів',
            'Калории': 'Калорії',
            'Средняя скорость, м/с': 'Середня швидкість, м/с',
            'Максимальная скорость, м/с': 'Максимальна швидкість, м/с',
            'Средний темп, секунд/км': 'Середній темп, секунд/км',
            'Набор высоты, метров': 'Набір висоти, метрів',
            'Потеря высоты, метров': 'Втрата висоти, метрів',
            'Интенсивность': 'Інтенсивність',
            'Описание': 'Опис',
            'Сохранить': 'Зберегти',
            'Отмена': 'Скасувати',
            'Основные показатели': 'Основні показники',
            'Длительность': 'Тривалість',
            'Расстояние': 'Відстань',
            'Средний темп': 'Середній темп',
            'Частота сердечных сокращений': 'Частота серцевих скорочень',
            'Скорость': 'Швидкість',
            'Средняя скорость': 'Середня швидкість',
            'Максимальная скорость': 'Максимальна швидкість',
            'Рельеф': 'Рельєф',
            'Набор высоты': 'Набір висоти',
            'Потеря высоты': 'Втрата висоти',
            'Эффект тренировки': 'Ефект тренування',
            'Аэробный эффект': 'Аеробний ефект',
            'Анаэробный эффект': 'Анаеробний ефект',
            'Высота': 'Висота',
            'Минимальная': 'Мінімальна',
            'Максимальная': 'Максимальна',
            'Средняя': 'Середня',
            'Температура': 'Температура',
            'Время в зонах ЧСС': 'Час у зонах пульсу',
            'Нет данных о зонах ЧСС': 'Немає даних про зони пульсу',
            'Силовая тренировка': 'Силове тренування',
            'Дополнительная информация': 'Додаткова інформація',
            'Статус:': 'Статус:',
            'Интенсивность:': 'Інтенсивність:',
            'Субъективная нагрузка:': 'Суб’єктивне навантаження:',
            'Время окончания:': 'Час завершення:',
            'ID активности Garmin:': 'ID активності Garmin:',
            'Запись создана:': 'Запис створено:',
            'Последнее обновление:': 'Останнє оновлення:',
            '← Дневник': '← Щоденник активності',
            'Персональный тренер с учётом профиля и тренировочной истории':
                'Персональний тренер з урахуванням профілю та історії тренувань',
            'Новый диалог': 'Нова розмова',
            'Диалоги': 'Розмови',
            'Загрузка диалогов…': 'Завантаження розмов…',
            'Загрузить предыдущие сообщения': 'Завантажити попередні повідомлення',
            'Сообщение AI-тренеру': 'Повідомлення для AI Coach',
            'Отправить': 'Надіслати',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах':
                'AI Coach не замінює лікаря. У разі болю, травми чи небезпечних симптомів',
            '                    обратитесь к медицинскому специалисту.':
                '                    зверніться до медичного фахівця.',
            'Пн': 'Пн',
            'Вт': 'Вт',
            'Ср': 'Ср',
            'Чт': 'Чт',
            'Пт': 'Пт',
            'Сб': 'Сб',
            'Вс': 'Нд',
            'Не настроено': 'Не налаштовано',
            'Garmin подключён': 'Garmin підключено',
            'Данные сохранены, синхронизация не выполнена':
                'Дані збережено, синхронізацію не виконано',
            'Учётные данные сохранены': 'Облікові дані збережено',
            'График истории веса': 'Графік історії ваги',
            'Дата измерения': 'Дата вимірювання',
            'Сохранить измерение': 'Зберегти вимірювання',
            'Укажите дату и положительный вес.':
                'Вкажіть дату та додатну вагу.',
            'Стаж должен быть числом не меньше нуля.':
                'Стаж має бути числом не меншим за нуль.',
            'Укажите от 1 до 21 тренировки в неделю.':
                'Вкажіть від 1 до 21 тренування на тиждень.',
            'Не удалось проверить подключение.':
                'Не вдалося перевірити підключення.',
            'Не удалось загрузить расписание Garmin.':
                'Не вдалося завантажити розклад Garmin.',
            'Сохранение профиля...': 'Збереження профілю...',
            'Не удалось сохранить профиль.': 'Не вдалося зберегти профіль.',
            'Для отправки ключа откройте приложение через HTTPS.':
                'Відкрийте застосунок через HTTPS, щоб надіслати ключ.',
            'Введите Gemini API Key.': 'Введіть ключ Gemini API.',
            'Сохранение ключа...': 'Збереження ключа...',
            'Ключ сохранён.': 'Ключ збережено.',
            'Не удалось сохранить ключ.': 'Не вдалося зберегти ключ.',
            'Для отправки учётных данных откройте приложение через HTTPS.':
                'Відкрийте застосунок через HTTPS, щоб надіслати облікові дані.',
            'Введите Garmin Email и Password.':
                'Введіть електронну пошту та пароль Garmin.',
            'Сохранение данных...': 'Збереження облікових даних...',
            'Данные Garmin сохранены.': 'Облікові дані Garmin збережено.',
            'Не удалось сохранить данные Garmin.':
                'Не вдалося зберегти облікові дані Garmin.',
            'Укажите два разных времени синхронизации.':
                'Вкажіть два різні часи синхронізації.',
            'Сохранение расписания...': 'Збереження розкладу...',
            'Расписание Garmin сохранено.': 'Розклад Garmin збережено.',
            'Для изменения учётных данных откройте приложение через HTTPS.':
                'Відкрийте застосунок через HTTPS, щоб змінити облікові дані.',
            'Удаление данных...': 'Видалення облікових даних...',
            'Ключ удалён.': 'Ключ видалено.',
            'Данные Garmin удалены.': 'Облікові дані Garmin видалено.',
            'Не удалось удалить учётные данные.':
                'Не вдалося видалити облікові дані.',
            'Для изменения пароля откройте приложение через HTTPS.':
                'Відкрийте застосунок через HTTPS, щоб змінити пароль.',
            'Новый пароль должен содержать не менее 12 символов.':
                'Новий пароль має містити щонайменше 12 символів.',
            'Обновление пароля...': 'Оновлення пароля...',
            'Пароль изменён.': 'Пароль змінено.',
            'Не удалось изменить пароль.': 'Не вдалося змінити пароль.',
            'Для удаления аккаунта откройте приложение через HTTPS.':
                'Відкрийте застосунок через HTTPS, щоб видалити обліковий запис.',
            'Введите текущий пароль для подтверждения.':
                'Введіть поточний пароль для підтвердження.',
            'Удалить аккаунт и ВСЕ связанные данные без возможности восстановления?':
                'Назавжди видалити обліковий запис і ВСІ пов’язані дані?',
            'Удаление аккаунта...': 'Видалення облікового запису...',
            'Аккаунт и связанные данные удалены.':
                'Обліковий запис і пов’язані дані видалено.',
            'Не удалось удалить аккаунт.':
                'Не вдалося видалити обліковий запис.',
            'Войдите, чтобы управлять профилем и подключениями.':
                'Увійдіть, щоб керувати профілем і підключеннями.',
            'Сохранение тренировки...': 'Збереження тренування...',
            'Тренировка сохранена.': 'Тренування збережено.',
            'Сервер вернул некорректный список тренировок.':
                'Сервер повернув некоректний список тренувань.',
            'Не удалось загрузить тренировки. Попробуйте обновить страницу.':
                'Не вдалося завантажити тренування. Спробуйте оновити сторінку.',
            'На эту дату тренировок нет.': 'На цю дату тренувань немає.',
            'Войдите, чтобы сохранять самочувствие.':
                'Увійдіть, щоб зберігати показники самопочуття.',
            'Не удалось загрузить показатели.':
                'Не вдалося завантажити показники.',
            'Сохранение...': 'Збереження...',
            'Показатели сохранены.': 'Показники збережено.',
            'Не удалось сохранить показатели.':
                'Не вдалося зберегти показники.',
            'Войдите, чтобы загрузить показатели Garmin.':
                'Увійдіть, щоб завантажити показники Garmin.',
            'шагов': 'кроків',
            'Последние данные Garmin Connect загружены':
                'Останні дані Garmin Connect завантажено',
            'Последние данные Garmin Connect отсутствуют':
                'Останні дані Garmin Connect відсутні',
            'Не удалось загрузить последние показатели Garmin Connect.':
                'Не вдалося завантажити останні показники Garmin Connect.',
            'Ошибка при загрузке анализа': 'Помилка завантаження аналізу',
            'Войдите, чтобы синхронизировать Garmin.':
                'Увійдіть, щоб синхронізувати Garmin.',
            'Синхронизация...': 'Синхронізація...',
            'Выполняется синхронизация Garmin...':
                'Виконується синхронізація Garmin...',
            'Синхронизация уже выполняется.':
                'Синхронізація вже виконується.',
            'Garmin: синхронизация завершена':
                'Garmin: синхронізацію завершено',
            'Garmin: синхронизация завершена частично':
                'Garmin: синхронізацію завершено частково',
            'Garmin: ошибка синхронизации': 'Garmin: помилка синхронізації',
            'Выбранное местное время не существует в этом часовом поясе.':
                'Вибраного місцевого часу не існує в цьому часовому поясі.',
            'Общее число подходов': 'Загальна кількість підходів',
            'Периоды отдыха': 'Періоди відпочинку',
            'Общее число повторений': 'Загальна кількість повторень',
            'Время выполнения подходов': 'Тривалість підходу',
            'Общее время отдыха': 'Загальний час відпочинку',
            'Среднее время подхода': 'Середня тривалість підходу',
            'Garmin Connect не предоставил данные подходов для этой тренировки.':
                'Garmin Connect не надав дані підходів для цього тренування.',
            'Запись Garmin': 'Запис Garmin',
            'Тип записи': 'Тип запису',
            'Повторения': 'Повторення',
            'Категория': 'Категорія',
            'Группа упражнений': 'Група вправ',
            'Активность Garmin': 'Активність Garmin',
            'Числовые показатели должны быть неотрицательными.':
                'Числові показники мають бути невід’ємними.',
            'Минуты должны быть в диапазоне от 0 до 59.':
                'Кількість хвилин має бути від 0 до 59.',
            'Подробная информация о тренировке': 'Докладна інформація про тренування',
            'Сессия истекла. Войдите снова, чтобы продолжить.':
                'Сеанс завершився. Увійдіть знову, щоб продовжити.',
            'Не удалось выполнить запрос. Попробуйте позже.':
                'Не вдалося виконати запит. Спробуйте пізніше.',
            'Не удалось проверить состояние синхронизации Garmin.':
                'Не вдалося перевірити стан синхронізації Garmin.',
            'Состояние синхронизации потеряно. Проверьте Runtime Logs сервера.':
                'Стан синхронізації втрачено. Перевірте журнали сервера.',
            'Загрузка подробностей тренировок...': 'Завантаження подробиць тренувань...',
            'Синхронизация Garmin...': 'Синхронізація Garmin...',
            'Синхронизация Garmin ожидает запуска...': 'Синхронізація Garmin у черзі...',
            'Изменения сохранены.': 'Зміни збережено.',
            'Не удалось сохранить тренировку.': 'Не вдалося зберегти тренування.',
            'Некорректный идентификатор тренировки.': 'Некоректний ідентифікатор тренування.',
            'Ошибка загрузки активности.': 'Помилка завантаження активності.',
            'Упражнение': 'Вправа',
            'Данные подхода отсутствуют': 'Дані підходу відсутні',
            'Нагрузка': 'Навантаження',
            'день': 'день',
            'дня': 'дні',
            'дней': 'днів',
            'Sport Diary App — Главная': 'Sport Diary — Головна',
            'Sport Diary — Последняя активность': 'Sport Diary — Остання активність',
            'Тренировка': 'Тренування',
            'Добавлено вручную': 'Додано вручну',
            'Подробная информация': 'Докладніше',
            'Время': 'Час',
            'Вид': 'Тип',
            'Не удалось получить данные активности.': 'Не вдалося завантажити дані активності.',
            'Сохранённые активности Garmin не найдены.': 'Збережених активностей Garmin не знайдено.',
            'Тренировка не найдена или недоступна.': 'Тренування не знайдено або воно недоступне.',
            'Войдите в аккаунт, чтобы открыть AI Coach.': 'Увійдіть, щоб відкрити AI Coach.',
            'Создайте диалог и задайте вопрос AI-тренеру.':
                'Створіть розмову та поставте запитання AI Coach.',
            'Начните новый разговор.': 'Почніть нову розмову.',
            'Диалог удалён.': 'Розмову видалено.',
            'Загружаю историю…': 'Завантаження історії…',
            'Сохранение изменений...': 'Збереження змін...',
            'Сессия истекла. Войдите снова и повторите сохранение.':
                'Сеанс завершився. Увійдіть знову та повторіть збереження.',
            'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.':
                'Внутрішня помилка сервера. Перевірте міграції бази даних і журнали застосунку.',
            'Статус Garmin:': 'Статус Garmin:',
            'Не удалось загрузить показатели Garmin.': 'Не вдалося завантажити показники Garmin.',
            'Не указана': 'Не вказано',
            'Не указан': 'Не вказано',
            'Польза тренировки:': 'Користь тренування:',
            'Обратитесь к медицинскому специалисту.': 'Зверніться до медичного фахівця.',
            'обратитесь к медицинскому специалисту.': 'зверніться до медичного фахівця.',
            'Вы': 'Ви',
            'Удалить диалог': 'Видалити розмову',
            'Загружаю историю…': 'Завантаження історії…',
            'Начните новый разговор.': 'Почніть нову розмову.',
            'Диалог удалён.': 'Розмову видалено.',
            'AI Coach готовит ответ…': 'AI Coach готує відповідь…',
            'Войдите в аккаунт, чтобы управлять профилем и подключениями.':
                'Увійдіть, щоб керувати профілем і підключеннями.',
            'Изменить': 'Змінити',
            'Проверьте формат даты и времени.': 'Перевірте формат дати й часу.',
            'Данные ожидают загрузки при следующей синхронизации Garmin.':
                'Дані буде завантажено під час наступної синхронізації Garmin.',
            'Не удалось получить данные. Повторите синхронизацию Garmin.':
                'Не вдалося отримати дані. Повторіть синхронізацію Garmin.',
            'Нет корректных данных о зонах ЧСС': 'Немає коректних даних про зони пульсу',
            'Источник силовых данных': 'Джерело даних силового тренування',
            'Упражнения': 'Вправи',
            'Сохранение изменений...': 'Збереження змін...',
            'Сессия истекла. Войдите снова и повторите сохранение.':
                'Сеанс завершився. Увійдіть знову та повторіть збереження.',
            'Данные тренировки из Дневника активности':
                'Дані тренування зі щоденника активності',
            'Неверный email или пароль.': 'Неправильна електронна адреса або пароль.',
            'Ошибка входа.': 'Не вдалося увійти.',
            'Ошибка регистрации.': 'Не вдалося зареєструватися.',
            'Пользователь с таким email уже зарегистрирован.':
                'Обліковий запис із цією адресою вже існує.',
            'Язык интерфейса сохранён.': 'Мову інтерфейсу збережено.',
            'Профиль сохранён.': 'Профіль збережено.',
            'Загрузка профиля...': 'Завантаження профілю...',
            'Не удалось загрузить профиль.': 'Не вдалося завантажити профіль.',
            'Нет активности': 'Немає активності',
            'Нет данных': 'Немає даних',
            'Добавлено вручную': 'Додано вручну',
            'Подробная информация': 'Докладніше',
            'Время': 'Час',
            'Вид': 'Тип',
            'Янв': 'Січ',
            'Фев': 'Лют',
            'Мар': 'Бер',
            'Апр': 'Кві',
            'Май': 'Тра',
            'Июн': 'Чер',
            'Июл': 'Лип',
            'Авг': 'Сер',
            'Сен': 'Вер',
            'Окт': 'Жов',
            'Ноя': 'Лис',
            'Дек': 'Гру',
            'Рассчитается автоматически': 'Розраховується автоматично',
            'Введите ваш основной вид спорта': 'Введіть ваш основний вид спорту',
            'Введите свой уровень подготовки': 'Введіть свій рівень підготовки',
            'Например, 3': 'Наприклад, 3',
            'Например, 4': 'Наприклад, 4',
            'Например, участвовал в городских стартах': 'Наприклад, брав участь у міських забігах',
            'Перечислите через запятую': 'Перелічіть через кому',
            'Например, 48': 'Наприклад, 48',
            'Например, пробежать полумарафон': 'Наприклад, пробігти півмарафон',
            'Например, Киевский полумарафон': 'Наприклад, Київський півмарафон',
            'Например, быстрее 2 часов': 'Наприклад, швидше ніж за 2 години',
            'Каждую цель укажите с новой строки': 'Кожну ціль вказуйте з нового рядка',
            'Например, пн, ср, сб': 'Наприклад, пн, ср, сб',
            'Например, утром или после 18:00': 'Наприклад, уранці або після 18:00',
            'Например, бег и силовые': 'Наприклад, біг і силові тренування',
            'Например, вт, чт': 'Наприклад, вт, чт',
            'Например, гантели, велотренажёр': 'Наприклад, гантелі, велотренажер',
            'Укажите важные условия или ограничения': 'Вкажіть важливі умови або обмеження',
            'Только то, что важно учитывать в тренировках': 'Лише те, що важливо враховувати під час тренувань',
            'Например, обычно восстанавливаюсь за день': 'Наприклад, зазвичай відновлююся за день',
            'Введите новый ключ для сохранения или замены': 'Введіть новий ключ, щоб зберегти або замінити його',
            'Введите email Garmin': 'Введіть електронну адресу Garmin',
            'Введите пароль для сохранения или замены': 'Введіть пароль, щоб зберегти або замінити його',
            'Иван Иванов': 'Іван Іванов',
            'Выйти из аккаунта': 'Вийти з облікового запису',
            'Обновить анализ': 'Оновити аналіз',
            'Открыть подробности последней активности': 'Відкрити подробиці останньої активності',
            'Закрыть': 'Закрити',
            'Разделы профиля': 'Розділи профілю',
            'График изменения веса': 'Графік зміни ваги',
            'Свой уровень подготовки': 'Власний рівень підготовки',
            'Понедельник': 'Понеділок',
            'Вторник': 'Вівторок',
            'Среда': 'Середа',
            'Четверг': 'Четвер',
            'Пятница': 'П’ятниця',
            'Суббота': 'Субота',
            'Воскресенье': 'Неділя',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах.':
                'AI Coach не замінює лікаря. У разі болю, травми чи небезпечних симптомів.',
            'AI Coach не заменяет врача. При боли, травме или опасных симптомах обратитесь к медицинскому специалисту.':
                'AI Coach не замінює лікаря. У разі болю, травми чи небезпечних симптомів зверніться до медичного фахівця.',
            'Не указан': 'Не вказано',
            'Польза тренировки:': 'Користь тренування:',
            'Внутренняя ошибка сервера. Проверьте миграции базы данных и логи приложения.':
                'Внутрішня помилка сервера. Перевірте міграції бази даних і журнали застосунку.',
            'Не удалось получить данные активности.': 'Не вдалося завантажити дані активності.',
            'Напишите о тренировке, самочувствии или цели…':
                'Запитайте про тренування, самопочуття чи ціль…',
            'История диалогов': 'Історія розмов',
            'Диалог с AI-тренером': 'Розмова з AI Coach',
            'Рассчитается автоматически': 'Розраховується автоматично',
            'Введите ваш основной вид спорта': 'Введіть ваш основний вид спорту',
            'Введите свой уровень подготовки': 'Введіть свій рівень підготовки',
            'Например, 3': 'Наприклад, 3',
            'Например, 4': 'Наприклад, 4',
            'Например, участвовал в городских стартах': 'Наприклад, брав участь у міських забігах',
            'Перечислите через запятую': 'Перелічіть через кому',
            'Например, 48': 'Наприклад, 48',
            'Например, пробежать полумарафон': 'Наприклад, пробігти півмарафон',
            'Например, Киевский полумарафон': 'Наприклад, Київський півмарафон',
            'Например, быстрее 2 часов': 'Наприклад, швидше ніж за 2 години',
            'Каждую цель укажите с новой строки': 'Кожну ціль вказуйте з нового рядка',
            'Например, пн, ср, сб': 'Наприклад, пн, ср, сб',
            'Например, утром или после 18:00': 'Наприклад, уранці або після 18:00',
            'Например, бег и силовые': 'Наприклад, біг і силові тренування',
            'Например, вт, чт': 'Наприклад, вт, чт',
            'Например, гантели, велотренажёр': 'Наприклад, гантелі, велотренажер',
            'Укажите важные условия или ограничения': 'Вкажіть важливі умови або обмеження',
            'Только то, что важно учитывать в тренировках': 'Лише те, що важливо враховувати під час тренувань',
            'Например, обычно восстанавливаюсь за день': 'Наприклад, зазвичай відновлююся за день',
            'Введите новый ключ для сохранения или замены': 'Введіть новий ключ, щоб зберегти або замінити його',
            'Введите email Garmin': 'Введіть електронну адресу Garmin',
            'Введите пароль для сохранения или замены': 'Введіть пароль, щоб зберегти або замінити його',
            'Иван Иванов': 'Іван Іванов',
            'Выйти из аккаунта': 'Вийти з облікового запису',
            'Обновить анализ': 'Оновити аналіз',
            'Открыть подробности последней активности': 'Відкрити подробиці останньої активності',
            'Закрыть': 'Закрити',
            'Разделы профиля': 'Розділи профілю',
            'График изменения веса': 'Графік зміни ваги',
            'Свой уровень подготовки': 'Власний рівень підготовки',
            'Пользователь с таким email уже зарегистрирован.':
                'Обліковий запис із цією адресою вже існує.',
            'Требуется авторизация.': 'Потрібна авторизація.',
            'Сессия недействительна или истекла.': 'Сеанс недійсний або завершився.',
            'Пользователь сессии не найден.': 'Користувача сеансу не знайдено.',
            'CSRF-проверка не пройдена.': 'Перевірку CSRF не пройдено.',
            'Передача учётных данных разрешена только по HTTPS.':
                'Облікові дані можна надсилати лише через HTTPS.',
            'Текущий пароль указан неверно.': 'Поточний пароль неправильний.',
            'Не удалось безопасно обновить пароль.': 'Не вдалося безпечно оновити пароль.',
            'Не удалось безопасно удалить данные аккаунта.':
                'Не вдалося безпечно видалити дані облікового запису.',
            'Сначала настройте Gemini API Key в разделе подключений.':
                'Спочатку налаштуйте ключ Gemini API у розділі підключень.',
            'Gemini временно недоступен.': 'Gemini тимчасово недоступний.',
            'Диалог не найден.': 'Розмову не знайдено.',
            'limit должен быть от 1 до 200.': 'Значення limit має бути від 1 до 200.',
            'Не удалось получить ответ AI-тренера. Ваше сообщение сохранено; попробуйте отправить его ещё раз.':
                'Не вдалося отримати відповідь AI Coach. Повідомлення збережено; спробуйте надіслати його ще раз.',
            'Не удалось выполнить AI-анализ. Попробуйте позже.':
                'Не вдалося виконати AI-аналіз. Спробуйте пізніше.',
            'Не удалось получить показатели Garmin из базы данных.':
                'Не вдалося отримати показники Garmin із бази даних.',
            'Сначала сохраните данные Garmin Connect в настройках профиля.':
                'Спочатку збережіть дані Garmin Connect у налаштуваннях профілю.',
            'Не удалось выполнить синхронизацию Garmin.': 'Не вдалося синхронізувати Garmin.',
            'Пакетная обработка используется только в Vercel.':
                'Пакетна обробка доступна лише у Vercel.',
            'Не удалось синхронизировать данные сна Garmin.':
                'Не вдалося синхронізувати дані сну Garmin.',
            'Защищённое хранилище Garmin временно недоступно.':
                'Захищене сховище Garmin тимчасово недоступне.',
            'Не удалось безопасно обновить данные Garmin.':
                'Не вдалося безпечно оновити дані Garmin.',
            'Не удалось безопасно сохранить данные Garmin.':
                'Не вдалося безпечно зберегти дані Garmin.',
            'Время автоматической синхронизации должно различаться.':
                'Час автоматичної синхронізації має відрізнятися.',
            'Сначала сохраните данные Garmin Connect.':
                'Спочатку збережіть дані Garmin Connect.',
            'Не удалось сохранить расписание Garmin.': 'Не вдалося зберегти розклад Garmin.',
            'Не удалось безопасно удалить сохранённые данные Garmin.':
                'Не вдалося безпечно видалити збережені дані Garmin.',
            'Ручной источник данных отключён.': 'Ручне введення даних вимкнено.',
            'Заполните хотя бы один показатель.': 'Вкажіть хоча б один показник.'
        }
    };

    const supportedLanguages = new Set(['en', 'ru', 'uk']);
    const textSources = new WeakMap();
    const attributeSources = new WeakMap();
    let activeLanguage = 'en';
    let observer;

    function normalizeLanguage(language) {
        return supportedLanguages.has(language) ? language : 'en';
    }

    function sourceForTranslation(value) {
        const normalized = value.trim().replace(/\s+/g, ' ');
        if (activeLanguage === 'ru') return normalized;
        if (translations[activeLanguage][normalized]) return normalized;
        for (const language of ['en', 'uk']) {
            const source = Object.keys(translations[language]).find(
                key => translations[language][key] === normalized
            );
            if (source) return source;
        }
        return normalized;
    }

    function translateValue(source) {
        const dictionary = translations[activeLanguage] || {};
        const normalized = source.trim().replace(/\s+/g, ' ');
        const exact = dictionary[normalized];
        if (exact) return exact;

        let value = normalized;
        if (activeLanguage === 'en') {
            value = value
                .replace(/(\d+(?:[.,]\d+)?)\s*км\/ч/g, '$1 km/h')
                .replace(/(\d+(?:[.,]\d+)?)\s*ккал/g, '$1 kcal')
                .replace(/(\d+(?:[.,]\d+)?)\s*км(?=\s|$)/g, '$1 km')
                .replace(/(\d+(?:[.,]\d+)?)\s*м(?=\s|$)/g, '$1 m')
                .replace(/(\d+(?:[.,]\d+)?)\s*ч(?=\s|$)/g, '$1 h')
                .replace(/(\d+(?:[.,]\d+)?)\s*мин(?=\s|$)/g, '$1 min')
                .replace(/(\d+(?:[.,]\d+)?)\s*сек(?=\s|$)/g, '$1 sec');
        } else if (activeLanguage === 'uk') {
            value = value
                .replace(/(\d+(?:[.,]\d+)?)\s*км\/ч/g, '$1 км/год')
                .replace(/(\d+(?:[.,]\d+)?)\s*ккал/g, '$1 ккал')
                .replace(/(\d+(?:[.,]\d+)?)\s*км(?=\s|$)/g, '$1 км')
                .replace(/(\d+(?:[.,]\d+)?)\s*м(?=\s|$)/g, '$1 м')
                .replace(/(\d+(?:[.,]\d+)?)\s*ч(?=\s|$)/g, '$1 год')
                .replace(/(\d+(?:[.,]\d+)?)\s*мин(?=\s|$)/g, '$1 хв')
                .replace(/(\d+(?:[.,]\d+)?)\s*сек(?=\s|$)/g, '$1 с');
        }
        if (value !== source) return value;

        let match = normalized.match(/^Неделя: (.+) — (.+)$/);
        if (match) {
            const label = activeLanguage === 'en' ? 'Week' : 'Тиждень';
            return `${label}: ${match[1]} — ${match[2]}`;
        }
        match = normalized.match(/^Год: (\d{4})$/);
        if (match) return `${activeLanguage === 'en' ? 'Year' : 'Рік'}: ${match[1]}`;
        match = normalized.match(/^Активность: (.+)$/);
        if (match) return `${activeLanguage === 'en' ? 'Activity' : 'Активність'}: ${match[1]}`;
        match = normalized.match(/^(Синхронизация|Сохранено): (.+)$/);
        if (match) {
            const labels = activeLanguage === 'en'
                ? { 'Синхронизация': 'Synced', 'Сохранено': 'Saved' }
                : { 'Синхронизация': 'Синхронізація', 'Сохранено': 'Збережено' };
            return `${labels[match[1]]}: ${match[2]}`;
        }
        match = normalized.match(/^Источник сохранённых показателей: (.+)$/);
        if (match) {
            const label = activeLanguage === 'en'
                ? 'Source of saved metrics'
                : 'Джерело збережених показників';
            const manual = activeLanguage === 'en' ? 'manual entry' : 'ручне введення';
            return `${label}: ${match[1].replace('ручной ввод', manual)}`;
        }
        match = normalized.match(/^Загрузка показателей Garmin\.\.\. \((\d\/5)\)$/);
        if (match) {
            return `${activeLanguage === 'en' ? 'Loading Garmin metrics' : 'Завантаження показників Garmin'}... (${match[1]})`;
        }
        match = normalized.match(/^Загрузка тренировок Garmin\.\.\. \((\d+)\)$/);
        if (match) {
            return `${activeLanguage === 'en' ? 'Loading Garmin workouts' : 'Завантаження тренувань Garmin'}... (${match[1]})`;
        }
        return source;
    }

    function translateTree(root) {
        if (!root || activeLanguage === 'ru') {
            if (root) document.documentElement.lang = activeLanguage;
            return;
        }

        const nodes = [];
        if (root.nodeType === Node.TEXT_NODE) nodes.push(root);
        else {
            const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
            while (walker.nextNode()) nodes.push(walker.currentNode);
        }

        for (const node of nodes) {
            const raw = node.nodeValue;
            const trimmed = raw.trim();
            if (!trimmed) continue;
            let source = textSources.get(node);
            if (!source) {
                source = sourceForTranslation(trimmed);
                textSources.set(node, source);
            }
            const leading = raw.match(/^\s*/)[0];
            const trailing = raw.match(/\s*$/)[0];
            node.nodeValue = `${leading}${translateValue(source)}${trailing}`;
        }

        const elements = root.nodeType === Node.ELEMENT_NODE
            ? [root, ...root.querySelectorAll('*')]
            : [...root.parentElement?.querySelectorAll('*') || []];
        for (const element of elements) {
            for (const attribute of ['title', 'placeholder', 'aria-label']) {
                if (!element.hasAttribute(attribute)) continue;
                let sources = attributeSources.get(element);
                if (!sources) {
                    sources = {};
                    attributeSources.set(element, sources);
                }
                if (!(attribute in sources)) {
                    sources[attribute] = sourceForTranslation(
                        element.getAttribute(attribute)
                    );
                }
                element.setAttribute(
                    attribute,
                    translateValue(sources[attribute])
                );
            }
        }
        document.documentElement.lang = activeLanguage;
        document.title = translateValue(pageTitleSource);
    }

    function setLanguage(language, persist = true) {
        activeLanguage = normalizeLanguage(language);
        if (persist) {
            try {
                localStorage.setItem('sport-diary-language', activeLanguage);
            } catch (error) {
                console.warn('Could not store the interface language locally.', error);
            }
        }

        const walker = document.createTreeWalker(
            document.body,
            NodeFilter.SHOW_TEXT
        );
        while (walker.nextNode()) {
            const node = walker.currentNode;
            const source = textSources.get(node);
            if (source !== undefined) {
                const raw = node.nodeValue;
                const leading = raw.match(/^\s*/)[0];
                const trailing = raw.match(/\s*$/)[0];
                node.nodeValue = `${leading}${source}${trailing}`;
            }
        }
        for (const element of document.querySelectorAll('*')) {
            const sources = attributeSources.get(element);
            if (!sources) continue;
            for (const [attribute, source] of Object.entries(sources)) {
                element.setAttribute(attribute, source);
            }
        }

        if (observer) observer.disconnect();
        translateTree(document.body);
        if (observer) {
            if (!window.document?.body) return;
            observer.observe(window.document.body, {
                childList: true,
                characterData: true,
                subtree: true
            });
        }
        for (const selector of ['#profileLanguage', '#registerLanguage']) {
            const select = document.querySelector(selector);
            if (select) select.value = activeLanguage;
        }
        window.dispatchEvent(new CustomEvent('app-language-changed', {
            detail: { language: activeLanguage }
        }));
    }

    function locale() {
        return activeLanguage === 'uk' ? 'uk-UA' : activeLanguage === 'ru' ? 'ru-RU' : 'en-US';
    }

    window.AppI18n = {
        get language() {
            return activeLanguage;
        },
        locale,
        setLanguage,
        async loadUserLanguage() {
            const response = await fetch('/api/v1/auth/me', {
                credentials: 'same-origin',
            });
            if (!response.ok) return null;
            const user = await response.json();
            setLanguage(user.preferred_language || 'en');
            return user;
        }
    };

    document.addEventListener('DOMContentLoaded', () => {
        let storedLanguage = 'en';
        try {
            storedLanguage = localStorage.getItem('sport-diary-language') || 'en';
        } catch (_) {
            storedLanguage = 'en';
        }
        activeLanguage = normalizeLanguage(storedLanguage);
        translateTree(document.body);
        document.title = translateValue(pageTitleSource);
        observer = new MutationObserver(records => {
            observer.disconnect();
            for (const record of records) {
                if (record.type === 'characterData') {
                    const node = record.target;
                    const raw = node.nodeValue;
                    const trimmed = raw.trim();
                    if (!trimmed) continue;
                    const source = sourceForTranslation(trimmed);
                    textSources.set(node, source);
                    const leading = raw.match(/^\s*/)[0];
                    const trailing = raw.match(/\s*$/)[0];
                    const translated = `${leading}${translateValue(source)}${trailing}`;
                    if (node.nodeValue !== translated) {
                        node.nodeValue = translated;
                    }
                } else {
                    record.addedNodes.forEach(node => {
                        if (node.nodeType === Node.ELEMENT_NODE || node.nodeType === Node.TEXT_NODE) {
                            translateTree(node);
                        }
                    });
                }
            }
            const body = window.document?.body;
            if (!body) return;
            observer.observe(body, {
                childList: true,
                characterData: true,
                subtree: true
            });
        });
        observer.observe(document.body, {
            childList: true,
            characterData: true,
            subtree: true
        });
    });
})();
