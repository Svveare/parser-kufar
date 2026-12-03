# Карта проекта Kufi Bot

> Автоматически обновляемый индекс. Источник истины — код; генератор: `scripts/update_project_map.py`.

## Быстрый вход

| Нужно найти | Начать с | Следующие узлы |
|---|---|---|
| Точка входа / запуск | `main.py` | `handlers/__init__.py`, `poller.py`, `payments/webhook_server.py` |
| Любая кнопка / экран | `bot_ui.py` + `handlers/nav.py` | специализированный handler и `tests/` |
| Поиск / рассылка | `poller.py` | `marketplace/`, `user_matching.py`, `filters.py`, `db.py` |
| Источник объявлений | `marketplace/registry.py` | адаптер площадки + `*_fetch.py` |
| Схема / запрос БД | `db.py` | `config.py`, тест `tests/test_db_geo.py` или тематический тест |
| Настройка / BotHost | `config.py`, `.env.example` | `README.md`, `main.py` |

## Функциональные маршруты

### Маршрутизатор, карта проекта и поиск файлов

Файлы: `scripts/project_router.py`, `scripts/update_project_map.py`, `docs/FEATURE_ROUTES.json`, `docs/PROJECT_MAP.md`, `docs/MODULE_INDEX.json`, `docs/DEPENDENCIES.md`, `docs/ROUTER_RULES.md`, `README.md`, `docs/REFACTOR_AUDIT.md`.
Символы: `main`, `build`, `generate_module_index`, `generate_project_map`, `generate_dependencies`.
Проверки: `tests/test_project_router.py`.

### Аудит структуры и план рефакторинга

Файлы: `docs/REFACTOR_AUDIT.md`, `ARCHITECTURE.md`, `docs/PROJECT_MAP.md`, `docs/DEPENDENCIES.md`, `scripts/update_project_map.py`.
Символы: `build`, `collect_file`, `_fetch_catalog_groups`, `_dispatch_due`.

### Запуск и жизненный цикл бота

Файлы: `main.py`, `handlers/__init__.py`, `poller.py`, `payments/webhook_server.py`.
Символы: `main`, `poller`, `router`, `start_webhook_server`.

### Главное меню, кнопки и UX Telegram

Файлы: `bot_ui.py`, `handlers/nav.py`, `handlers/start.py`, `handlers/__init__.py`, `handlers/goods.py`, `handlers/goods_ui.py`, `docs/UX_NAVIGATION.md`.
Символы: `home_text`, `home_keyboard`, `on_nav_callback`, `present_home`, `on_onboarding_begin`, `settings_screen_text`, `settings_keyboard`, `location_screen_text`, `location_keyboard`.
Проверки: `tests/test_goods_handlers.py`.

### Ручная загрузка объявлений (VIP, полный свежий поиск)

Файлы: `bot_ui.py`, `handlers/nav.py`, `poller.py`, `marketplace/keys.py`, `marketplace/registry.py`.
Символы: `load_user_ads_now`, `load_all_vip_ads_now`, `_fetch_catalog_groups`, `_send_ad`, `mark_seen`.
Проверки: `tests/test_poller.py`, `tests/test_vip_limits.py`.

### Регистрация, профиль и пользователи

Файлы: `handlers/start.py`, `handlers/helpers.py`, `db.py`, `bot_ui.py`.
Символы: `present_home`, `on_start`, `add_user`, `get_user`, `process_referral_signup`.

### Категории товаров, бренды и модели

Файлы: `product_catalog.py`, `kufar_catalog.py`, `avito_catalog.py`, `handlers/goods.py`, `handlers/goods_ui.py`, `db.py`.
Символы: `normalize_category`, `model_label`, `_goods_categories_keyboard`, `_goods_mobile_brands_keyboard`, `_xiaomi_keyboard`, `_toggle_catalog_keyword`.
Проверки: `tests/test_goods_tree.py`, `tests/test_vip_limits.py`, `tests/test_xiaomi_catalog.py`, `tests/test_kufar_catalog.py`.

### Парсер и география Kufar

Файлы: `kufar_fetch.py`, `marketplace/kufar.py`, `kufar_catalog.py`, `kufar_geo.py`, `geo/kufar_geo.json`, `scripts/build_kufar_geo.py`.
Символы: `fetch_ads_for_key`, `fetch_for_key`, `normalize_listing`, `search_places`.

### Парсер Avito, фиды и география России

Файлы: `avito_fetch.py`, `avito_live.py`, `avito_catalog.py`, `avito_geo.py`, `filters_avito.py`, `marketplace/avito.py`, `geo/avito_geo.json`, `docs/AVITO_DATA_CHANNEL.md`.
Символы: `fetch_live_ads_for_key`, `fetch_feed_ads_for_key`, `fetch_search_ads_for_key`, `fetch_for_key`, `normalize_feed_ad`.
Проверки: `tests/test_avito_environment_safety.py`.

### Маршрутизация маркетплейсов и нормализация объявлений

Файлы: `marketplace/protocol.py`, `marketplace/registry.py`, `marketplace/keys.py`, `marketplace/types.py`, `marketplace/kufar.py`, `marketplace/avito.py`.
Символы: `MarketplaceAdapter`, `get_adapter`, `FetchKey`, `group_users_by_fetch_key`, `NormalizedAd`.

### Фильтры и сопоставление объявлений

Файлы: `filters.py`, `filters_avito.py`, `user_matching.py`, `product_catalog.py`.
Символы: `matches_filters`, `ideal_passes`, `match_ads_for_user`, `_condition_filter_matches`, `update_condition_filter`.
Проверки: `tests/test_filters.py`, `tests/test_ideal_filters.py`, `tests/test_user_condition_filter.py`, `tests/test_avito_track.py`.

### Планировщик, кэш, рассылка и отправка объявлений

Файлы: `poller.py`, `user_matching.py`, `formatter.py`, `db.py`, `marketplace/keys.py`.
Символы: `poller`, `_dispatch_due`, `_fetch_catalog_groups`, `_process_user`, `_send_ad`.
Проверки: `tests/test_poller.py`, `tests/test_price_retention.py`.

### SQLite, схема БД и миграции

Файлы: `db.py`, `config.py`, `.gitignore`.
Символы: `init_db`, `_sqlite_path`, `_connect`, `get_user`, `get_active_users`.
Проверки: `tests/test_db_geo.py`, `tests/test_price_retention.py`, `tests/test_referrals.py`.

### VIP, платежи и RollyPay

Файлы: `payments/rollypay.py`, `payments/fulfillment.py`, `payments/webhook_server.py`, `handlers/nav.py`, `handlers/admin.py`, `config.py`, `db.py`.
Символы: `verify_webhook_signature`, `fulfill_vip_payment`, `handle_rollypay_webhook`, `vip_text`.

### Форматирование карточек, цен и валют

Файлы: `formatter.py`, `currency_display.py`, `config.py`, `bot_ui.py`.
Символы: `format_ad`, `format_price_for_user`, `format_vip_plan_price`, `format_triple_price`.
Проверки: `tests/test_formatter_ad.py`, `tests/test_currency_display.py`.

### География и выбор города

Файлы: `kufar_geo.py`, `avito_geo.py`, `kufar_catalog.py`, `avito_catalog.py`, `geo/kufar_geo.json`, `geo/avito_geo.json`, `handlers/nav.py`, `bot_ui.py`.
Символы: `search_places`, `resolve_geo_path`, `update_geo`, `update_avito_geo`.

### Конфигурация, зависимости и деплой BotHost

Файлы: `config.py`, `.env.example`, `requirements.txt`, `README.md`, `main.py`.
Символы: `DB_PATH`, `TOKEN`, `AVITO_PROVIDER_CONFIGURED`, `APP_ENV`.

### Тесты и проверка качества

Файлы: `tests/`, `requirements.txt`, `tests/test_project_router.py`.
Символы: `TestCase`, `IsolatedAsyncioTestCase`.
Проверки: `tests/test_project_router.py`.

### Первый запуск и пошаговая настройка

Файлы: `handlers/start.py`, `handlers/nav.py`, `handlers/goods.py`, `handlers/goods_ui.py`, `bot_ui.py`, `assets/onboarding-placeholder.png`, `db.py`, `assets/kufi-logo.png`, `assets/kufi-mark.png`, `assets/kufi-brand-banner.png`, `docs/BRAND_ASSETS.md`.
Символы: `present_home`, `on_onboarding_begin`, `_continue_onboarding_callback`, `on_country`, `on_keywords_done`.
Проверки: `tests/test_goods_handlers.py`.

### Избранное и уведомления об изменении цены

Файлы: `db.py`, `poller.py`, `handlers/nav.py`, `formatter.py`.
Символы: `save_ad_snapshot`, `add_favorite`, `remove_favorite`, `get_favorites`, `favorite_links`, `update_favorite_price`, `_favorite_keyboard`, `_favorites_screen`, `on_favorite_callback`, `_process_user`.
Проверки: `tests/test_favorites.py`, `tests/test_poller.py`.

### Аналитика и рыночные цены

Файлы: `db.py`, `poller.py`, `handlers/nav.py`, `filters.py`, `currency_display.py`.
Символы: `market_price_stats`, `save_market_prices`, `avg_market_price`, `ad_device_key`.
Проверки: `tests/test_favorites.py`, `tests/test_price_retention.py`, `tests/test_currency_display.py`.

### Региональные рынки, источники данных и валюты

Файлы: `marketplace/types.py`, `marketplace/registry.py`, `marketplace/avito.py`, `avito_fetch.py`, `currency_display.py`, `config.py`, `bot_ui.py`, `handlers/nav.py`, `docs/REGIONAL_MARKETS.md`, `docs/AVITO_DATA_CHANNEL.md`.
Символы: `AVITO_PROVIDER_CONFIGURED`, `format_triple_price`, `format_price_for_country`, `user_primary_source`, `get_adapter`.
Проверки: `tests/test_marketplace.py`, `tests/test_currency_display.py`, `tests/test_avito_track.py`, `tests/test_avito_environment_safety.py`, `tests/test_formatter_ad.py`.

### Расширенные фильтры смартфонов

Файлы: `db.py`, `bot_ui.py`, `handlers/nav.py`, `user_matching.py`, `config.py`.
Символы: `update_condition_filter`, `_condition_filter_matches`, `price_presets_keyboard`, `memory_keyboard`.
Проверки: `tests/test_user_condition_filter.py`, `tests/test_filters.py`.

### Пробный VIP, напоминания и персональная скидка

Файлы: `db.py`, `config.py`, `poller.py`, `bot_ui.py`, `handlers/nav.py`, `payments/fulfillment.py`.
Символы: `claim_vip_trial`, `get_vip_expiring_users`, `claim_vip_lifecycle_event`, `_send_vip_lifecycle`, `get_expired_vip_offer_candidates`, `claim_vip_discount_offer`, `complete_vip_discount_offer`, `vip_plans_text`, `vip_plans_keyboard`.
Проверки: `tests/test_subscription_lifecycle.py`, `tests/test_vip_payments.py`.

### Обращения пользователей в поддержку и ответы администраторов

Файлы: `handlers/support.py`, `handlers/states.py`, `handlers/__init__.py`, `bot_ui.py`, `db.py`, `config.py`.
Символы: `open_support`, `receive_support_message`, `start_admin_reply`, `send_admin_reply`, `consume_support_cooldown`, `release_support_cooldown`.
Проверки: `tests/test_subscription_lifecycle.py`.

### Автоматическая очистка недоступных объявлений из избранного

Файлы: `poller.py`, `kufar_fetch.py`, `db.py`, `config.py`.
Символы: `check_listing_availability`, `get_favorites_to_verify`, `record_favorite_availability`, `_verify_saved_favorites`.
Проверки: `tests/test_favorite_availability.py`, `tests/test_favorites.py`.

## Каталог модулей

| Путь | Назначение | Основные символы |
|---|---|---|
| `avito_catalog.py` | Параметры поиска Avito для внешнего collector и экспериментального web-endpoint. | `search_params_from_key, live_search_params_for_model, live_search_params_from_key` |
| `avito_fetch.py` | Mock и JSON feed Avito (без парсинга avito.ru). | `_load_mock_ads, normalize_feed_ad, _title_matches_models, _geo_matches, filter_ads_for_key, fetch_mock_ads_for_key, _parse_feed_payload, _read_feed_file` |
| `avito_geo.py` | Avito RU settlements: static map + text search (preview UI). | `AvitoGeoPlace, _norm, resolve_geo_path, _load_places, _shortcut_place, search_places, place_to_option` |
| `avito_live.py` | Экспериментальный fetch через внутренний web-endpoint Avito; не публичный API. | `_absolute_url, _extract_price, _extract_photos, parse_live_item, _parse_live_payload, _fetch_live_http, fetch_live_ads_for_key` |
| `bot_ui.py` | Тексты и клавиатуры бота — отдельно от обработчиков. | `help_text, _kw_count, _memory_display, condition_filter_label, _vip_status_lines, referral_link_for_user, back_row, settings_back_row` |
| `config.py` | см. функциональные маршруты выше | `format_local_datetime, get_vip_plan, format_memory_volume, format_price, _nearest_preset, map_max_price_on_country_switch, format_price_for_country, format_price_for_user` |
| `currency_display.py` | Тройное отображение цен по стране: BY — Br · $ · ₽, RU — ₽ · Br · $. | `_fmt_int, _fmt_byn, _fmt_usd, _fmt_rub, _fmt_kzt, _fmt_uah, _ceil_money, _triple_from_byn` |
| `db.py` | см. функциональные маршруты выше | `_norm_username, _norm_promo_code, _norm_memory_volumes, _memory_csv, _keywords_csv, _trim_keywords_for_regular, _regular_search_limits_sql, _parse_memory_csv` |
| `filters.py` | Правила отбора объявлений под подписку пользователя. | `normalize, normalize_for_exchange_match, ad_full_text, ad_headline, ad_matching_text, _contains_stem, is_whole_phone_listing, _contains_phrase` |
| `filters_avito.py` | Анти-мусор для объявлений Avito (RU). | `avito_thin_junk_reason` |
| `formatter.py` | см. функциональные маршруты выше | `_esc, _format_list_time, _HTMLTruncator, truncate_ad_caption, format_ad, format_status` |
| `goods_tree.py` | Дерево «Товары»: линейки по категориям. | `line_slug_for_catalog_entry, apple_lines_map, samsung_line_slug_for_catalog_entry, samsung_lines_map, laptop_line_slug_for_catalog_entry, laptop_lines_map, tablet_line_slug_for_catalog_entry, tablet_lines_map` |
| `handlers/__init__.py` | Сборка всех Telegram-роутеров. | `—` |
| `handlers/admin.py` | Админ-панель: статистика, пользователи, VIP, промокоды. | `admin_home_text, admin_main_keyboard, _admin_stats_text, _admin_stats_keyboard, _admin_users_page_text, _admin_users_keyboard, _admin_user_keyboard, _admin_delete_confirm_keyboard` |
| `handlers/goods.py` | Callback-кнопки выбора моделей (goods, bulk, gt, st). | `show_category_screen, _toggle_catalog_keyword, _on_line_toggle_callback, on_bulk_select_callback, on_goods_callback, on_samsung_series_callback, on_line_toggle_callback, on_laptop_line_toggle` |
| `handlers/goods_ui.py` | Клавиатуры и тексты раздела «Товары» (без Telegram-роутера). | `_max_keyword_slots, _flatten_groups, _apple_models, _samsung_models, _xiaomi_models, _samsung_series_models, _samsung_series_for_line, _samsung_line_back_button` |
| `handlers/helpers.py` | Общие хелперы Telegram-хендлеров. | `is_vip_user, is_admin, actor_user_id, _norm_tg_username, sync_username_from_message, sync_username_from_callback, load_user_from_message, enrich_username_from_get_chat` |
| `handlers/nav.py` | Меню: главная, цена, память, VIP, пауза, промокод. | `on_vip_trial, on_vip_buy, on_vip_discount50, on_vip_check, _price_presets_for_user, price_presets_keyboard, on_memory_toggle, on_city_region` |
| `handlers/start.py` | Старт, рефералка. | `extract_referral_code, present_home, on_onboarding_begin, on_start, on_any_text` |
| `handlers/states.py` | см. функциональные маршруты выше | `PromoCodeState, CustomPriceState, CityInputState, AdminPromoState, AdminUserSearchState, AdminVipGrantState, UserSupportState, AdminSupportReplyState` |
| `handlers/support.py` | User support inbox with a simple per-user anti-spam cooldown. | `_cancel_keyboard, open_support, cancel_support, receive_support_message, reject_non_text_support, start_admin_reply, send_admin_reply` |
| `kufar_catalog.py` | Каталог фасетов Kufar search-api: модели (phm), память (ppm), города (rgn).  Параметры сняты с GET search-api/v2/search/rendered-paginated. Мультивыбор известных моделей: phm=v.or:6085,6087 и ppm=v.or:20,25. Для новых моделей без phm используется осторожный query fallback; совпадения всё равно перепроверяются строгим фильтром модели на стороне бота. | `_norm_token, or_facet, normalize_city, city_label, user_city_label, user_rgn, user_ar, city_rgn` |
| `kufar_fetch.py` | Загрузка и нормализация объявлений с API Kufar. | `_retry_delay, _plain_description, _cache_description, _param, _param_label, _build_location, _build_summary, _price_from_cents` |
| `kufar_geo.py` | Kufar BY settlements: static map + text search for city picker. | `GeoPlace, _norm, resolve_geo_path, _load_places, _shortcut_place, search_places` |
| `logging_setup.py` | Единая настройка логов для процесса бота. | `configure_logging, log_exception` |
| `main.py` | см. функциональные маршруты выше | `main` |
| `marketplace/__init__.py` | Marketplace package — импорты точечные из подмодулей, без тяжёлого __init__. | `—` |
| `marketplace/avito.py` | Адаптер Avito: mock, разрешённый search API/feed и экспериментальный live endpoint. | `AvitoAdapter` |
| `marketplace/keys.py` | Fetch-ключи рассылки: source + категория + geo + модели + память. | `user_primary_source, user_is_kufar_pollable, user_is_avito_pollable, _kufar_geo_key, _avito_geo_key, fetch_key_for_user, group_users_by_fetch_key` |
| `marketplace/kufar.py` | Адаптер Kufar.by. | `KufarAdapter` |
| `marketplace/protocol.py` | Интерфейс адаптера маркетплейса. | `MarketplaceAdapter` |
| `marketplace/registry.py` | Реестр адаптеров маркетплейсов. | `get_adapter` |
| `marketplace/types.py` | Общие типы маркетплейсов (Kufar, Avito). | `NormalizedAd, normalize_country, normalize_primary_source, default_source_for_country` |
| `payments/__init__.py` | RollyPay VIP checkout and webhook. | `—` |
| `payments/fulfillment.py` | VIP payment fulfillment: create invoice + grant after paid. | `usd_to_rub_amount, resolve_plan_amount_rub, make_order_id, start_vip_checkout, fulfill_vip_payment, notify_vip_granted, check_and_fulfill_payment, poll_pending_vip_payments` |
| `payments/rollypay.py` | Async RollyPay API client + webhook HMAC verification. | `RollyPayError, format_amount_rub, verify_webhook_signature, _request, create_payment, get_payment, get_rub_usdt_rate` |
| `payments/webhook_server.py` | HTTP webhook server for RollyPay (alongside Telegram polling). | `_is_paid_event, _extract_ids, handle_health, handle_rollypay_webhook, create_webhook_app, start_webhook_server, vip_payment_poll_loop` |
| `poller.py` | Фоновая рассылка: парсинг Kufar и отправка подходящих объявлений подписчикам. | `_evict_stale_fetch_cache, _first_run_digest_msg, _description_candidates, _ingest_market_prices_from_ads, _is_vip_user, _poll_source, _user_interval, _user_last_run` |
| `product_catalog.py` | Категории товаров бота: одна активная на пользователя.  Смартфоны — Apple, Samsung и актуальные флагманы Xiaomi. Ноутбуки / планшеты / часы — только Apple, примерно с 2020. | `normalize_category, category_label, is_phones_category, _token_label, model_label` |
| `scripts/build_kufar_geo.py` | One-off: build data/kufar_geo.json from Kufar import documentation. | `fetch_doc, parse_places, main` |
| `scripts/project_router.py` | Find relevant Kufi Bot files using the generated feature and module maps. | `tokens, score, main` |
| `scripts/update_project_map.py` | Build a searchable code/navigation map for the Kufi Bot repository. | `module_name, discover_python_files, local_import_name, collect_file, load_features, validate_feature_routes, generate_module_index, generate_project_map` |
| `tests/test_avito_environment_safety.py` | Проверяет, что mock Avito и локальный JSON-файл не активируются в production. | `AvitoEnvironmentSafetyTests` |
| `tests/test_avito_track.py` | Avito adapter, mock/feed fetch, and poll eligibility. | `AvitoAdapterTests, AvitoMockFetchTests, AvitoFeedFetchTests, AvitoCatalogTests, AvitoLiveFetchTests, AvitoSearchFetchTests, AvitoRegistryTests, AvitoProviderUrlValidationTests` |
| `tests/test_currency_display.py` | Тройное отображение цен. | `CurrencyDisplayTests` |
| `tests/test_db_geo.py` | DB geo columns and update_geo. | `GeoDbTests` |
| `tests/test_favorite_availability.py` | Conservative Kufar sold/unavailable checks for saved listings. | `FakeResponse, FakeSession, next_data, FavoriteAvailabilityTests` |
| `tests/test_favorites.py` | Избранное, снимки объявлений и отслеживание изменения цены. | `FavoriteTests` |
| `tests/test_filters.py` | Тесты правил отбора объявлений. | `_ad, ExchangeAdTests, SmartFilterTests, JunkListingTests, MemoryFilterTests, SamsungFilterTests` |
| `tests/test_formatter_ad.py` | Формат карточки объявления. | `FormatAdTests` |
| `tests/test_formatter_time.py` | см. функциональные маршруты выше | `FormatterTimeTests` |
| `tests/test_geo.py` | Geo lookup: search_places and local filter. | `GeoSearchTests, GeoLocationFilterTests` |
| `tests/test_goods_handlers.py` | Проверка, что ветка «Товары» не падает с NameError. | `GoodsUiImportTests, HomeUiTests, ModelLabelTests, MessageFormattingTests` |
| `tests/test_goods_tree.py` | Тесты разбиения каталога по линейкам товаров. | `GoodsTreeTests` |
| `tests/test_ideal_filters.py` | Тесты VIP-потока «Идеальные (бета)». | `_ad, IdealBatteryParserTests, IdealPreTests, IdealStrictTests, IdealBaseFilterTests` |
| `tests/test_iphone_catalog.py` | New flagship iPhone models remain available to search. | `IPhoneCatalogTests` |
| `tests/test_kufar_catalog.py` | Каталожные запросы Kufar: фасеты, ключ fetch, группировка пользователей. | `CatalogParamsTests, FetchKeyTests, CatalogFilterTests, CatalogMatchSafetyTests, NormalizeListingTests` |
| `tests/test_legacy_migration.py` | Проверка, что новые поля не уничтожают старые аккаунты и платежи. | `LegacyMigrationTests` |
| `tests/test_marketplace.py` | Marketplace layer: types, registry, Kufar adapter. | `MarketplaceNormalizeTests, MarketplaceRegistryTests` |
| `tests/test_negotiable_mode.py` | VIP-режим договорной цены и защита метки «ниже рынка». | `_user, _ad, NegotiableDetectionTests` |
| `tests/test_poller.py` | Интервалы poller: VIP часто, обычные реже, без полной паузы после цикла. | `PollerIntervalTests, PollerFetchCacheTests, DescriptionCandidateTests, AvitoDeliveryTests, DescriptionCacheTests` |
| `tests/test_polling_card_delivery.py` | Inline favorite controls stay attached to the listing's first photo/card. | `ListingDeliveryTests, MarketBadgeDeliveryTests` |
| `tests/test_price_format.py` | UI price formatting by country. | `PriceFormatTests` |
| `tests/test_price_retention.py` | Тесты retention таблиц цен (market_prices, sent_prices). | `_reload_db, PriceRetentionTests` |
| `tests/test_project_router.py` | Smoke tests for the repository navigation router. | `ProjectRouterTests` |
| `tests/test_referrals.py` | Тесты реферальной системы (in-memory SQLite). | `_reload_db, ReferralTests` |
| `tests/test_sprint2.py` | Тесты спринта 2: пагинация Kufar, prune seen_ads, poll timestamps. | `_reload_db, Sprint2Tests` |
| `tests/test_subscription_lifecycle.py` | One-time VIP trial, lifecycle dedupe, and support rate-limit tests. | `SubscriptionLifecycleTests` |
| `tests/test_user_condition_filter.py` | Проверки дополнительных фильтров по состоянию устройства. | `ConditionFilterTests` |
| `tests/test_vip_limits.py` | Regular keyword/memory limits and VIP demotion trim. | `VipDemotionLimitsTests` |
| `tests/test_vip_payments.py` | RollyPay webhook signature and VIP payment DB flow. | `RollyPaySignatureTests, VipPlanTests, VipPaymentDbTests` |
| `tests/test_xiaomi_catalog.py` | Проверка компактного каталога актуальных флагманов Xiaomi. | `XiaomiCatalogTests, SamsungCatalogTests` |
| `user_matching.py` | Сопоставление объявлений Kufar с фильтрами пользователя (ядро рассылки). | `_is_avito_user, _memory_filter_for, _avito_junk_reject, geo_location_matches, _condition_filter_matches, _is_negotiable_ad, _passes_base, _log_reject` |

## Машиночитаемые индексы

- `MODULE_INDEX.json` — Python-модули, символы, обработчики Telegram и локальные импорты.
- `FEATURE_ROUTES.json` — маршруты от пользовательских задач к файлам и тестам.
- `DEPENDENCIES.md` — зависимости между модулями.
- `ROUTER_RULES.md` — обязательный алгоритм поиска и изменения кода.
