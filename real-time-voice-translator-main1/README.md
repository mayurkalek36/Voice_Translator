<div align="center">
<h1> LinguaSync: Real-Time Voice Translator v3 </h1> <a href="#"><img alt="language" src="https://user-images.githubusercontent.com/132539454/278971782-9453805e-e2e6-4d99-b1de-cf8fcd3e7105.svg"></a>
</div>

**LinguaSync v3** is an upgraded desktop voice translator with **online and offline modes**, translation memory, emotion detection, meeting mode, camera OCR, and subtitle export.

### v3 Features

| Feature | Description |
|---------|-------------|
| 🎙️ Voice translation | Speak → translate → hear result in real time |
| 🌐 Online / Offline | Google APIs (online) or Whisper + Argos + pyttsx3 (offline) |
| 🧠 Context memory | Remembers recent conversation turns |
| 😊 Emotion detection | Tags happy / sad / angry / neutral tone |
| 👂 Noise cancellation | Auto ambient noise calibration |
| 👥 Meeting mode | Multiple speakers with separate transcripts |
| 📸 Camera translator | Point camera at text → OCR → translate |
| 🔄 Translation memory | SQLite cache for frequent phrases |
| 📺 Subtitles | Export SRT / JSON for video workflows |

See [UPGRADE_ROADMAP.md](UPGRADE_ROADMAP.md) for the full upgrade plan (voice cloning, live video, web app).

### Dependencies
    Python 3.10–3.11, gTTS, pyaudio, playsound, deep-translator, SpeechRecognition, google-transliteration-api
    Optional offline: openai-whisper, argostranslate, pyttsx3
    Optional camera: opencv-python, pytesseract


### Quick setup (Windows)

```powershell
.\setup.ps1          # core only
.\setup.ps1 -All     # offline + web + camera + voice clone
python main.py       # desktop app
python run_server.py # web app at http://127.0.0.1:8765
```

### Getting started

1. Clone this project and create virtualenv (recommended) and activate virtualenv.
    ```
    # Create virtualenv
    python -m venv env
 
    # Linux/MacOS
    source env/bin/activate
    
    # Windows
    env\Scripts\activate
    ```
    
2. Install require dependencies.
    ```
    pip install --upgrade wheel
    
    pip install -r requirements.txt
    ```

3. Run code and speech (have fun).
    ```
    python main.py
    ```

### Program Flow:
<a href="#"><img src="https://github.com/SamirPaulb/real-time-voice-translator/assets/77569653/73dd62d6-798d-4129-aff3-16d6d932a817" alt="Block Diagram of Voice Translator"></a>


### Install Windows/Linux/Mac Application <a href="https://github.com/SamirPaulb/real-time-voice-translator/releases/latest"><img src="https://user-images.githubusercontent.com/132539454/278971282-8d676023-a03a-463c-8e55-3f0afe6e3e58.svg" alt="DOWNLOAD"></a>

I am using <a href="https://github.com/marcelotduarte/cx_Freeze/tree/main">cx_Freeze</a> to build executable file of this app. The build settings can be changed by modifying the <a href="https://github.com/SamirPaulb/real-time-voice-translator/blob/main/setup.py">setup.py</a> file.

##### Build installer containing all the files:
- Windows: ```python setup.py bdist_msi```
- Linux: ```python setup.py bdist_rpm```
- Mac: ```python setup.py bdist_mac```


### GUI 
<a href="#"><img src="https://github.com/SamirPaulb/real-time-voice-translator/assets/77569653/f96a4115-a88f-4096-9a00-954b8527d872" alt="App GUI"></a>

