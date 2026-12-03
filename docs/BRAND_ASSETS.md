# Kufi brand assets

The supplied Kufi symbol is retained as the original source asset. The bot must not redraw, replace, or approximate this logo.

## Files

- `assets/kufi-logo.png` — square source logo for Telegram bot profile/avatar setup.
- `assets/kufi-logo-original.webp` — original WebP source supplied for this project.
- `assets/kufi-mark.png` — transparent crop of the supplied symbol, used in generated artwork.
- `assets/kufi-welcome-banner.png` — primary branded welcome banner sent to first-time users by `handlers/start.py`.
- `assets/onboarding-placeholder.png` — legacy fallback if the primary banner is unavailable.
- `assets/kufi-avatar-512.png` — ready-to-upload 512×512 circular avatar composition for BotFather.
- `assets/kufi-brand-banner.png` — secondary brand banner, for optional marketing/help surfaces.

## Telegram constraints

Telegram renders inline keyboards and chat text in the user's Telegram client. A bot cannot force a custom font or apply custom colours to native inline keyboard buttons. Kufi therefore uses the native Telegram text face with a restrained emoji vocabulary, HTML emphasis, compact card structure, and the supplied black/light-blue identity.

To set the bot's Telegram profile picture, upload `assets/kufi-avatar-512.png` via BotFather (or `assets/kufi-logo.png` for the mark-only variant). The bot cannot change its own profile picture through ordinary message handlers.
