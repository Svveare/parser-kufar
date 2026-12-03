# Kufi Bot — крупное обновление

## Доработка поиска, карточек и фирменного оформления

- Добавлен VIP-режим **«Договорная цена»**: он пропускает только объявления без числовой цены (пустая/нулевая цена) и сохраняет остальные фильтры товара, модели, памяти, состояния и географии.
- Режим **«Ниже рынка»** исключает договорные объявления. Метка `🔥 НИЖЕ РЫНКА · −N%` теперь показывается первой строкой только при числовой цене, доступной средней по модели и фактическом превышении порога скидки.
- Сравнение с рыночной средней применяется также к обычным карточкам, если для модели накоплена достаточная выборка.
- Кнопка избранного находится в том же сообщении, что и карточка объявления. Для VIP первое фото содержит описание и кнопку; дополнительные фотографии отправляются отдельным альбомом. Отдельное сообщение только с кнопкой больше не создаётся.
- Первый экран регистрации получил новую фирменную иллюстрацию. В проект включены оригинальный логотип Kufi и прозрачный знак для оформления будущих экранов.
- Обновлены инструкции и проектная карта; первая регистрация и её пошаговая последовательность сохранены.

### Ограничение Telegram по шрифтам и кнопкам

Бот не может принудительно менять шрифт чата или цвет стандартных inline-кнопок: эти элементы отрисовывает Telegram-клиент. Фирменный стиль применяется через оригинальный знак, иллюстрации, лаконичные тексты, HTML-акценты и визуальную структуру карточек.

## Реализовано

- Приветственный экран первого запуска с фирменной иллюстрацией Kufi и пошаговой настройкой.
- Обновлённое главное меню; ручная полная выгрузка доступна только VIP.
- Свежий ручной поиск для VIP: обходит историю `seen_ads`, использует текущие фильтры, сортирует по цене и помечает успешно отправленные лоты, чтобы автоматический poller не дублировал их.
- Автоматическая рассылка отдельно от ручной выгрузки; синхронизация общим lock на пользователя.
- Фотографии только VIP, максимум 5; первое фото объединено с текстовой карточкой и inline-кнопкой избранного, остальные — в альбоме.
- Избранное, добавление/удаление с карточки и отслеживание повышения/снижения цены только у избранных лотов.
- Аналитика цены с медианой, диапазоном, средним, числом наблюдений и пояснением надёжности выборки.
- Фильтры цены, памяти и состояния; обычный тариф — до 5 моделей, VIP — без лимита.
- Компактный выбор моделей: количество, до трёх названий и счётчик остальных.
- Каталог актуальных флагманов Xiaomi: 17 Ultra, 18 Pro, 18 Pro Max, 18 Fold; Galaxy S26 / S26+ / S26 Ultra добавлены в S-серию. Для моделей без Kufar `phm` добавлен текстовый fallback по названию с последующей строгой фильтрацией.
- Валютное форматирование KZT/UAH подготовлено; цены в этих странах пока не появятся в поиске, потому что сами источники данных не подключены.
- Additive SQLite migrations: сохраняют старые аккаунты, VIP и платежи.
- Обновлена машинная карта проекта и маршруты функций.

## UX и единый стиль сообщений

- Главное меню сведено к основным действиям; параметры поиска сгруппированы в одном экране настроек.
- Все основные экраны оформлены по единой схеме: короткий заголовок, понятное текущее состояние, разделитель и краткая подсказка.
- Обновлены тексты карточек объявлений, аналитики, избранного, VIP-тарифов, оплаты, промокодов, выбора города и административных экранов.
- Системные уведомления приведены к единому тону: ручная проверка, первая рассылка, изменение цены, завершение и активация VIP.
- HTML в карточках объявлений безопасно экранируется; длинный текст обрезается с сохранением закрывающих тегов и ссылки на источник.
- Первый запуск и пошаговая регистрация сохранены без редизайна.

## Ограничения источников

- Беларусь / Kufar — работающий production-парсер.
- Россия / Avito — адаптер поддерживает разрешённый search endpoint или JSON feed. Без настроенного реального источника Avito недоступен. `AVITO_ENABLED` по умолчанию false, экспериментальный внутренний endpoint выключен, dev mock и feed-file работают только при `APP_ENV=development/test`.
- Казахстан / OLX.kz и Украина / OLX.ua — пока не подключены к production-парсерам. Поисковые URL-пути ограничены robots.txt; официальное OLX Partner API не предназначено для чтения объявлений других пользователей. UI явно показывает, что рынки ожидают разрешённый источник. KZT/UAH форматирование не означает, что парсинг этих стран готов.

Не включайте обход CAPTCHA, авторизации, антибот-защиты и технических ограничений площадок.

## Ручная VIP-загрузка

Полная выгрузка берёт все совпадения, полученные из страниц, доступных настроенной глубине поиска (`KUFAR_MAX_PAGES`), и отправляет их последовательно. В текущем `.env.example` глубина Kufar — 2 страницы по 40 объявлений; увеличение глубины повышает время запроса и нагрузку на Kufar.

## Перед деплоем

1. Сделайте резервную копию `/app/data/bot.db` в BotHost.
2. Сохраните текущие environment variables; не заменяйте `.env` шаблоном.
3. Убедитесь, что `DB_PATH=/app/data/bot.db`.
4. Установите/сохраните `TOKEN`, `ADMIN_IDS` и актуальные ключи RollyPay.
5. Для Avito укажите `AVITO_ENABLED=true` и один реальный, разрешённый `AVITO_SEARCH_URL` либо `AVITO_FEED_URL`; тестовые домены из примеров не используйте.
6. Переключите деплой BotHost на `master` только после успешного push.
7. После запуска проверьте `/start`, настройки пользователя, избранное, авто-уведомления и тестовую VIP-загрузку.

## Проверки этой сборки

- `python -m compileall -q .` — синтаксис всех Python-файлов проверен.
- `python -m compileall -q .` — синтаксис Python-файлов проверен.
- `python scripts/update_project_map.py --check` — карта актуальна (73 Python-модуля).
- `PYTHONPATH=. pytest -q --ignore=tests/test_goods_handlers.py --ignore=tests/test_poller.py --ignore=tests/test_polling_card_delivery.py --ignore=tests/test_vip_payments.py` — **212 тестов пройдены**.
- Четыре Telegram-интеграционных набора исключены из-за отсутствия `aiogram` в среде подготовки; сама зависимость остаётся в `requirements.txt`. Реальную отправку сообщений и live-запуск на BotHost здесь проверить нельзя. После установки нужно проверить `/start`, пробный VIP, напоминания, скидочное предложение, обращение в поддержку и очистку избранного.


## Growth & retention update

- Added a one-time 24-hour VIP trial per account. The claim is atomic and persisted; the trial button is no longer shown after activation.
- Added subscription reminders at 8, 4, 2 and 1 hour before expiry, deduplicated against the exact subscription expiry timestamp.
- Added a one-time 50% offer for the 30-day VIP plan after expiry, only when RollyPay is enabled. Normal free search remains available.
- Improved the VIP catalog with 7 / 30 / 90-day options, approximate local currency + USD, and purchase-popularity labels based only on completed payments and a minimum sample.
- Added contextual “Подробнее с VIP” action to free listing cards; no repeated upsell message is sent separately.
- Added user support inbox with one text request per hour and an admin reply flow.
- Added conservative favorite availability verification: only remove a listing after two explicit unavailable checks; CAPTCHA, rate limits and transport errors never trigger deletion.
- Added iPhone 18 Pro and iPhone 18 Pro Max catalog entries using the controlled full-text fallback when a dedicated Kufar facet is unavailable.
- Improved market-price reliability: median-based typical price after broad ratio, IQR and MAD outlier filtering; both public market-price hints and below-market badges require at least five usable observations.
- Added database indexes for subscription plan sales and background work. Updated first-run welcome image to `assets/kufi-welcome-banner.png`; retained the supplied Kufi mark and added a BotFather-ready avatar file `assets/kufi-avatar-512.png`.
