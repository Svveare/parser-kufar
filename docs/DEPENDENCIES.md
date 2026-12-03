# Зависимости модулей

> Генерируется из локальных Python-imports. Динамические импорты и зависимости через данные/БД могут отсутствовать.

## `avito_catalog.py`

Зависит от: `product_catalog`.

## `avito_fetch.py`

Зависит от: `avito_catalog`, `config`, `filters`, `marketplace.keys`, `marketplace.types`, `product_catalog`.

## `avito_live.py`

Зависит от: `avito_catalog`, `avito_fetch`, `config`, `filters_avito`, `marketplace.keys`.

## `bot_ui.py`

Зависит от: `avito_catalog`, `config`, `currency_display`, `db`, `kufar_catalog`, `marketplace.types`, `product_catalog`.

## `config.py`

Зависит от: `product_catalog`.

## `currency_display.py`

Зависит от: `config`, `marketplace.types`.

## `db.py`

Зависит от: `config`, `kufar_catalog`, `marketplace.types`, `product_catalog`.

## `filters.py`

Зависит от: `config`.

## `filters_avito.py`

Зависит от: `filters`.

## `formatter.py`

Зависит от: `config`, `currency_display`, `kufar_catalog`, `marketplace.types`, `product_catalog`.

## `goods_tree.py`

Зависит от: `product_catalog`.

## `handlers/__init__.py`

Зависит от: `handlers.admin`, `handlers.goods`, `handlers.nav`, `handlers.start`, `handlers.support`.

## `handlers/admin.py`

Зависит от: `db`, `handlers.helpers`, `handlers.states`, `logging_setup`.
Обработчики Telegram:
- `on_admin_callback` (строка 275): `admin_router.callback_query(lambda c: (c.data or '').startswith('adm:'))`
- `on_admin_random_promos_text` (строка 522): `admin_router.message(AdminPromoState.waiting_random, F.text, ~F.text.startswith('/'))`
- `on_admin_manual_promo_text` (строка 575): `admin_router.message(AdminPromoState.waiting_manual, F.text, ~F.text.startswith('/'))`
- `on_admin_promo_delete_text` (строка 621): `admin_router.message(AdminPromoState.waiting_delete, F.text, ~F.text.startswith('/'))`
- `on_admin_user_search_text` (строка 646): `admin_router.message(AdminUserSearchState.waiting_username, F.text, ~F.text.startswith('/'))`
- `on_admin_vip_grant_days` (строка 697): `admin_router.message(AdminVipGrantState.waiting_days, F.text, ~F.text.startswith('/'))`

## `handlers/goods.py`

Зависит от: `bot_ui`, `db`, `goods_tree`, `handlers.goods_ui`, `handlers.helpers`, `logging_setup`, `product_catalog`.
Обработчики Telegram:
- `on_bulk_select_callback` (строка 213): `router.callback_query(lambda c: (c.data or '').startswith('bulk:'))`
- `on_goods_callback` (строка 344): `router.callback_query(lambda c: (c.data or '').startswith('goods:'))`
- `on_samsung_series_callback` (строка 397): `router.callback_query(lambda c: (c.data or '').startswith('sg:'))`
- `on_line_toggle_callback` (строка 419): `router.callback_query(lambda c: (c.data or '').startswith(('gt:', 'st:', 'xt:')))`
- `on_laptop_line_toggle` (строка 452): `router.callback_query(lambda c: (c.data or '').startswith('lt:'))`
- `on_tablet_line_toggle` (строка 465): `router.callback_query(lambda c: (c.data or '').startswith('pt:'))`
- `on_watch_line_toggle` (строка 478): `router.callback_query(lambda c: (c.data or '').startswith('wt:'))`
- `on_goods_category` (строка 491): `router.callback_query(lambda c: (c.data or '').startswith('gc:'))`
- `on_goods_category_confirm` (строка 517): `router.callback_query(lambda c: (c.data or '').startswith('gx:'))`
- `on_keywords_done` (строка 532): `router.callback_query(lambda c: (c.data or '') == 'kw:done')`

## `handlers/goods_ui.py`

Зависит от: `bot_ui`, `config`, `goods_tree`, `handlers.helpers`, `product_catalog`.

## `handlers/helpers.py`

Зависит от: `config`, `db`, `formatter`, `logging_setup`.

## `handlers/nav.py`

Зависит от: `avito_catalog`, `avito_geo`, `bot_ui`, `config`, `currency_display`, `db`, `filters`, `handlers.admin`, `handlers.goods_ui`, `handlers.helpers`, `handlers.states`, `kufar_catalog`, `kufar_geo`, `logging_setup`, `marketplace.types`, `payments.fulfillment`, `payments.rollypay`, `poller`, `product_catalog`.
Обработчики Telegram:
- `on_vip_trial` (строка 124): `router.callback_query(F.data == 'vip:trial')`
- `on_vip_buy` (строка 148): `router.callback_query(lambda c: (c.data or '').startswith('vip:buy:'))`
- `on_vip_discount50` (строка 185): `router.callback_query(F.data == 'vip:discount50')`
- `on_vip_check` (строка 224): `router.callback_query(lambda c: (c.data or '').startswith('vip:check:'))`
- `on_memory_toggle` (строка 302): `router.callback_query(lambda c: (c.data or '').startswith('mem:t:'))`
- `on_city_region` (строка 339): `router.callback_query(lambda c: (c.data or '').startswith('city:rgn:'))`
- `on_city_pick` (строка 375): `router.callback_query(lambda c: (c.data or '').startswith('city:pick:'))`
- `on_city_select` (строка 417): `router.callback_query(lambda c: (c.data or '').startswith('city:t:'))`
- `on_country` (строка 463): `router.callback_query(lambda c: (c.data or '').startswith('country:'))`
- `on_avito_city` (строка 539): `router.callback_query(lambda c: (c.data or '').startswith('avito:'))`
- `on_nav_callback` (строка 820): `router.callback_query(lambda c: (c.data or '').startswith('nav:'))`
- `on_nav_fsm_text` (строка 1231): `router.message(StateFilter(CityInputState.waiting_text, CustomPriceState.waiting_price, PromoCodeState.waiting_code), F.text, ~F.text.startswith('/'))`

## `handlers/start.py`

Зависит от: `bot_ui`, `config`, `db`, `handlers.helpers`.
Обработчики Telegram:
- `on_onboarding_begin` (строка 88): `router.callback_query(F.data == 'onboarding:begin')`
- `on_start` (строка 107): `router.message(CommandStart())`
- `on_any_text` (строка 113): `router.message(F.text, ~F.text.startswith('/'), StateFilter(None))`

## `handlers/support.py`

Зависит от: `config`, `db`, `handlers.helpers`, `handlers.states`.
Обработчики Telegram:
- `open_support` (строка 26): `router.callback_query(F.data == 'support:open')`
- `cancel_support` (строка 47): `router.callback_query(F.data == 'support:cancel')`
- `receive_support_message` (строка 59): `router.message(UserSupportState.waiting_message, F.text)`
- `reject_non_text_support` (строка 112): `router.message(UserSupportState.waiting_message)`
- `start_admin_reply` (строка 117): `router.callback_query(F.data.startswith('support:reply:'))`
- `send_admin_reply` (строка 139): `router.message(AdminSupportReplyState.waiting_reply, F.text)`

## `kufar_catalog.py`

Зависит от: `config`, `product_catalog`.

## `kufar_fetch.py`

Зависит от: `config`, `filters`, `kufar_catalog`.

## `logging_setup.py`

Зависит от: `config`.

## `main.py`

Зависит от: `bot_ui`, `config`, `db`, `handlers`, `logging_setup`, `payments.webhook_server`, `poller`.

## `marketplace/avito.py`

Зависит от: `avito_fetch`, `avito_live`, `config`, `marketplace.keys`, `marketplace.types`.

## `marketplace/keys.py`

Зависит от: `config`, `kufar_catalog`, `marketplace.types`, `product_catalog`.

## `marketplace/kufar.py`

Зависит от: `kufar_fetch`, `marketplace.keys`, `marketplace.types`.

## `marketplace/protocol.py`

Зависит от: `marketplace.keys`, `marketplace.types`.

## `marketplace/registry.py`

Зависит от: `marketplace.avito`, `marketplace.kufar`, `marketplace.protocol`, `marketplace.types`.

## `payments/__init__.py`

Зависит от: `payments.fulfillment`, `payments.rollypay`.

## `payments/fulfillment.py`

Зависит от: `config`, `db`, `payments.rollypay`.

## `payments/rollypay.py`

Зависит от: `config`.

## `payments/webhook_server.py`

Зависит от: `config`, `payments.fulfillment`, `payments.rollypay`.

## `poller.py`

Зависит от: `config`, `currency_display`, `db`, `filters`, `formatter`, `kufar_fetch`, `logging_setup`, `marketplace.keys`, `marketplace.registry`, `marketplace.types`, `product_catalog`, `user_matching`.

## `tests/test_avito_track.py`

Зависит от: `avito_catalog`, `avito_fetch`, `avito_live`, `marketplace.avito`, `marketplace.keys`, `marketplace.registry`, `marketplace.types`.

## `tests/test_currency_display.py`

Зависит от: `currency_display`, `marketplace.types`.

## `tests/test_db_geo.py`

Зависит от: `db`, `marketplace.types`.

## `tests/test_favorite_availability.py`

Зависит от: `kufar_fetch`.

## `tests/test_favorites.py`

Зависит от: `db`.

## `tests/test_filters.py`

Зависит от: `filters`.

## `tests/test_formatter_ad.py`

Зависит от: `formatter`.

## `tests/test_formatter_time.py`

Зависит от: `config`, `formatter`.

## `tests/test_geo.py`

Зависит от: `kufar_geo`, `user_matching`.

## `tests/test_goods_handlers.py`

Зависит от: `bot_ui`, `handlers.goods_ui`, `product_catalog`.

## `tests/test_goods_tree.py`

Зависит от: `config`, `goods_tree`, `product_catalog`.

## `tests/test_ideal_filters.py`

Зависит от: `filters`.

## `tests/test_iphone_catalog.py`

Зависит от: `filters`, `product_catalog`.

## `tests/test_kufar_catalog.py`

Зависит от: `filters`, `kufar_catalog`, `kufar_fetch`, `marketplace.keys`.

## `tests/test_legacy_migration.py`

Зависит от: `db`.

## `tests/test_marketplace.py`

Зависит от: `marketplace.kufar`, `marketplace.registry`, `marketplace.types`.

## `tests/test_negotiable_mode.py`

Зависит от: `db`, `user_matching`.

## `tests/test_poller.py`

Зависит от: `config`, `kufar_fetch`, `marketplace.keys`, `marketplace.types`, `poller`.

## `tests/test_polling_card_delivery.py`

Зависит от: `poller`.

## `tests/test_price_format.py`

Зависит от: `config`, `marketplace.types`.

## `tests/test_price_retention.py`

Зависит от: `config`, `db`.

## `tests/test_referrals.py`

Зависит от: `config`, `db`.

## `tests/test_sprint2.py`

Зависит от: `config`, `db`, `kufar_fetch`.

## `tests/test_subscription_lifecycle.py`

Зависит от: `config`, `db`.

## `tests/test_user_condition_filter.py`

Зависит от: `user_matching`.

## `tests/test_vip_limits.py`

Зависит от: `config`, `db`.

## `tests/test_vip_payments.py`

Зависит от: `config`, `db`, `payments.fulfillment`, `payments.rollypay`.

## `tests/test_xiaomi_catalog.py`

Зависит от: `goods_tree`.

## `user_matching.py`

Зависит от: `config`, `db`, `filters`, `filters_avito`, `marketplace.keys`, `marketplace.types`, `product_catalog`.
