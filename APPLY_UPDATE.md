# Applying this Kufi update

This ZIP is ready to merge into the existing repository. Its project files are placed directly at the archive root; there is no extra wrapper folder.

1. Extract **all contents directly into** `Kufi-Bot/parser-kufar` and allow replacement of existing project files.
2. Do not delete or replace `.git`, `.env`, or the existing `data/` folder/database. They are intentionally excluded from the ZIP.
3. Keep working on `master`. Review `git status`, run the bot and tests, then commit and push with `git push origin master`.
4. New optional tuning values are documented in `.env.example`; defaults work without adding them to the production `.env`.
5. To update the Telegram bot avatar, upload `assets/kufi-avatar-512.png` via BotFather. The bot cannot change its own profile picture through normal message handlers.

The first-time registration now uses `assets/kufi-welcome-banner.png` (with the previous onboarding image as fallback). The existing onboarding steps and user database are preserved.
