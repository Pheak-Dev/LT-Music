# LT-Music

Futuristic red + blue neon music player for Android, written in Python with Kivy and KivyMD.

- Worldwide online search with **full-length songs** from **Audius** (free, no key) plus Deezer metadata and 30-second previews
- Optional full-length Creative Commons tracks through **Jamendo** (free client ID)
- Local library scan, albums, artists, favorites, recents, playlists
- Player: play/pause, next/previous, seek, volume, shuffle, repeat, artwork
- Offline mode, loading and network error handling

## What is and isn't playable online

LT-Music only plays what the services allow. Results tagged `FULL` are complete songs; results tagged `30s` are previews.

| Source | What you get | Key needed |
| --- | --- | --- |
| Audius | **Full-length** songs that artists share through the Audius API (free, gated or premium tracks are skipped) | No |
| Deezer | Worldwide catalogue, artwork, **30-second licensed previews** (marked `30s`) | No |
| Jamendo | **Full-length** tracks that artists released for free streaming | Free client ID |
| Your phone | Any mp3, m4a, flac, ogg, wav, opus file | No |

Full commercial tracks are not available from free public APIs. LT-Music never bypasses subscriptions, DRM or access limits. For full-length tracks of major artists you would need a licensed streaming SDK (for example Spotify or Deezer partner access), which is a larger project.

## Project layout

```
LT-Music/
├── main.py                  app entry, navigation, mini player, dialogs
├── theme.py                 colours
├── widgets.py               neon / glass widgets
├── buildozer.spec           Android build config
├── requirements.txt
├── screens/                 home.py search.py library.py player.py settings.py
├── services/
│   ├── api_service.py       Deezer + Jamendo search, caching, error handling
│   ├── audio_service.py     queue, shuffle, repeat, Android MediaPlayer
│   └── music_service.py     local scan, favorites, playlists, JSON storage
├── tests/test_services.py   logic tests (no Kivy needed)
├── assets/                  images, icons, fonts (add your own)
└── .github/workflows/android.yml
```

## Build the APK from your phone (GitHub Actions)

You do not need to build on the phone itself. GitHub builds the APK for you.

### 1. Termux setup

```bash
pkg update && pkg upgrade -y
pkg install -y git python unzip
termux-setup-storage
```

### 2. Get the project into Termux

Download `LT-Music.zip`, then:

```bash
cd ~
unzip ~/storage/downloads/LT-Music.zip
cd LT-Music
```

### 3. Create the GitHub repository

1. On github.com create a new **empty** repository named `LT-Music` (no README).
2. Create a Personal Access Token: GitHub, Settings, Developer settings, Tokens (classic), scope `repo` and `workflow`.
3. In Termux:

```bash
git init
git branch -M main
git config user.name "Your Name"
git config user.email "you@example.com"
git add .
git commit -m "LT-Music first version"
git remote add origin https://github.com/YOUR_USERNAME/LT-Music.git
git push -u origin main
```

When asked for a password, paste the token.

### 4. Download the APK

1. Open the repository, tab **Actions**, workflow **Build LT-Music APK**.
2. The first build takes 20 to 40 minutes. Later builds are faster thanks to caching.
3. When it turns green, open the run and download **LT-Music-debug-apk** from Artifacts (a zip containing the `.apk`).
4. Unzip, open the APK on your phone and allow "install unknown apps".

## Jamendo full-length tracks (optional)

1. Register for a free app at developer.jamendo.com and copy the client ID.
2. In LT-Music open Settings, paste it into **Jamendo client ID**, tap Save.

The key is stored only on your phone. It is never in the repository. On a PC you can also set the `JAMENDO_CLIENT_ID` environment variable.

## Run on a computer (optional, for quick testing)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `git push` asks for password again and fails | Use the token, not your GitHub password. Check the token has `repo` and `workflow` scopes. |
| Actions build fails at `Build debug APK` | Open the failed step and read the last 30 lines. Most failures are a recipe or version problem; paste the log to get a fix. |
| App opens then closes | Install a build from the same workflow run; if it persists, run `adb logcat \| grep python` from a PC, or paste the Actions log. |
| Search says "No internet connection" | Check data/Wi-Fi and that Offline mode is off in Settings. |
| Songs show `30s` only | Expected for Deezer. Add a Jamendo client ID for full-length free music. |
| Library is empty | Tap the folder icon, allow music access, make sure music is in Music or Download. |
| Artwork missing | Artwork loads from the internet; it is blank offline. |
| Music stops when the app is in the background for a long time | See limitations. |

## Known limitations

- This code was written and logic-tested without an Android device or Kivy installed in the authoring environment. The services (API, storage, scanning, queue, shuffle, repeat) pass automated tests; the UI and the APK build have **not** been run yet, so expect to fix a few things on first launch.
- Background playback uses a wake lock and keeps the app alive when paused/backgrounded, but there is no foreground-service notification yet. Android may stop playback after a long time in the background on aggressive battery-saver phones.
- No equalizer, lyrics or downloads.
- Dark mode only.
