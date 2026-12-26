# Balasubramanian Chidambaram Chess

A 4D chess game (3D board plus time) with play and learn modes, coached by Google Gemini.
Built for Debian-based Linux such as MX Linux.

## Set up
1. Unzip, for example into your home folder, and open a terminal in the game folder.
2. Get a free key: https://aistudio.google.com/apikey
3. Run `nano chess.sh`, replace `PASTE_YOUR_KEY_HERE` with your key, then save (Ctrl+O, Enter, Ctrl+X).
4. Run `bash chess.sh`. The first run installs what is missing (internet needed, may ask for your sudo password).

## Add to the Games menu (optional)
After the game has opened once, run `bash install-chess-menu.sh`.
If you move the folder, run it again.

## How to play
- Click a piece, then its destination. Choose the promotion piece beforehand in the list.
- **Play / Learn:** Learn shows legal moves and explains your moves.
- **Opponent:** Gemini (you are White) or two players. Changing it starts a new game.
- **Level:** beginner, intermediate or strong.
- **Hint, Explain, Opening, Ask coach:** help from Gemini.
- **New game, Undo, Replay, Flip:** game controls.
- **Time slider:** view earlier moves. **Play from here** continues from that move and discards later ones.
- **Save game / Load game:** keep a game in a .json file and resume it.
- **3D tilt / Rotate board:** change the view.
- **Looks:** 60 board themes, 60 piece styles, custom colors, your own piece images, Reset looks.

## Good to know
- If Gemini cannot be reached, its side plays a random fallback move and shows the reason.
- Free tier limits apply, and Google may use free tier prompts to improve its products.
- Do not share `chess.sh` once it holds your key.
- Settings are saved in `~/.chess4d.json`.

## Troubleshooting
- Menu icon does nothing: run `bash chess.sh` in a terminal to see the error.
- Broken install: `rm -rf .venv`, then run `bash chess.sh` again.
- Model not available: add `export GEMINI_MODEL=gemini-3.8-flash` to `chess.sh`, above the last line.

## After cloning
Run `cp chess.sh.example chess.sh`, then add your key to chess.sh.
