STUDY SYSTEM (phone)  v1.0
Screens: Dashboard (XP/level/streak) -> Subject -> Topic -> Practice / Recall

PREVIEW ON PC
  python -m pip install kivy
  python main.py

BUILD THE APK (no Linux needed)
  1. Create a GitHub repo, upload EVERYTHING in this folder (keep .github/workflows).
  2. Repo > Actions > "Build APK" > Run workflow (first build ~15-25 min).
  3. Open the finished run > Artifacts > StudySystem-apk > download, unzip.
  4. Copy the .apk to the phone and install (allow "install unknown apps").

QUIZ JSON (Practice import/export) - see sample_quiz.json
  [ {"stem": "...", "choices": {"A":"..","B":"..","C":"..","D":".."}, "correct": "B"} ]
  Exports go to Downloads, or the app's own folder if the phone blocks that.
