# Telegram Moderation Bot

## Features
- Reply-based moderation:
  - ban
  - kick
  - mute
  - unmute
  - unban
- Warnings system with automatic punishment at 3 warnings
- Protection for non-admins:
  - delete links
  - delete long messages
  - anti-spam
- Call system:
  - typing `نداء` in the group notifies admins privately
  - cooldown: one call per minute per user
- Recurring message system:
  - set a message to repeat every X time
  - enable/disable/clear/status

## Setup
1. Copy `.env.example` to `.env`
2. Fill:
   - `BOT_TOKEN`
   - `OWNER_ID`
3. Install:
   ```bash
   pip install -r requirements.txt
   ```
4. Run:
   ```bash
   python bot.py
   ```

## Notes
- The bot must be an admin in the group with rights to delete messages, ban users, and restrict users.
- Admins are exempt from protection rules.
- Admin IDs are stored in SQLite.
- For private call notifications, the admins should start the bot in private at least once.
