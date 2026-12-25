# Skud on your own computer

GitHub starts its scheduled jobs late and skips some. A Windows computer that is awake can do them on time instead, with GitHub as the backup.

**Install:** open PowerShell and paste
```
irm https://raw.githubusercontent.com/SmaranKudapa/skud/main/pc/install.ps1 | iex
```
Then type your keys into the window that opens. It needs push access to the repo, so to use it on a fork, change the address in `install.ps1` and `engine.py`.

| | This computer, while on | GitHub |
|---|---|---|
| Stock runs, four a day | on time | takes over 45 minutes after the computer goes quiet, at its next check after you pause, or when a run is 90 minutes late |
| Today's prices | every 10 minutes | hourly |
| Prediction prices | saved every 15 minutes, only here | not possible |
| Practice accounts, paper bets and the watch list | starts them if GitHub's timer missed them | does them |

- It only works when nothing else needs the processor, uses two cores at most, and rests on battery and while a game or film is full screen. GitHub is only told about rests longer than 15 minutes.
- A step that has begun finishes before a pause takes hold. **Quit** stops at once.
- Everything is in `%LOCALAPPDATA%\Skud`. The keys are in Windows' password store.
- It uses the GitHub sign-in that Git keeps on the computer, to save results, start this repo's jobs and read how they went.
- It keeps itself up to date with `main`, and stays with the old version if the new one doesn't start. So whoever can change `main` can run code on this computer. Only you should be able to.
- Pretend money only. Nothing in it can place an order or a bet. It only asks GitHub to look after the practice accounts, whose keys stay there.
