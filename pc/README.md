# Skud on your own computer

GitHub starts its scheduled jobs late and skips some. A Windows computer that is awake can do them on time instead, with GitHub as the backup.

**Install:** open PowerShell and paste
```
irm https://raw.githubusercontent.com/SmaranKudapa/skud/main/pc/install.ps1 | iex
```
Then type your keys into the window that opens. It needs push access to the repo, so to use it on a fork, change the address in `install.ps1` and `engine.py`.

| | This computer, while on | GitHub |
|---|---|---|
| Stock runs, four a day | on time | takes over 45 minutes after the computer goes quiet, or at the next hourly check after you pause |
| Today's prices | every 10 minutes | hourly |
| Prediction prices | saved every 15 minutes, only here | not possible |
| Paper bets and the watch list | starts them if GitHub's timer missed them | does them |

- It only works when nothing else needs the processor, uses two cores at most, and rests on battery and while a game or film is full screen.
- A step that has begun finishes before a pause takes hold. **Quit** stops at once.
- Everything is in `%LOCALAPPDATA%\Skud`. The keys are in Windows' password store.
- It uses the GitHub sign-in that Git keeps on the computer, to save results and start this repo's jobs.
- It keeps itself up to date with `main`, so whoever can change `main` can run code on this computer. Only you should be able to.
- Paper only. Nothing in it can place an order or a bet.
