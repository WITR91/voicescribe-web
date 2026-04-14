from flask import Flask, render_template_string, request, jsonify
import os
import csv
import io
import tempfile
from urllib import request as urlrequest
from faster_whisper import WhisperModel

app = Flask(__name__)
model_cache = {}

SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vQXCdXjXGwOAPVg5SZg63_4pUef-Aod8TYXgVgs5BvNBISYw4FURl-w5E_SRy_ZQDo253TZDI2zafq8/pub?output=csv"

LANGUAGES = {
    "Auto-detect": "", "English": "en", "Spanish": "es", "French": "fr",
    "German": "de", "Italian": "it", "Portuguese": "pt", "Dutch": "nl",
    "Russian": "ru", "Chinese": "zh", "Japanese": "ja", "Korean": "ko",
    "Arabic": "ar", "Hindi": "hi", "Turkish": "tr", "Polish": "pl",
    "Ukrainian": "uk", "Vietnamese": "vi", "Thai": "th", "Indonesian": "id",
    "Tagalog": "tl", "Swahili": "sw", "Swedish": "sv", "Romanian": "ro",
}


def validate_key(key):
    key = key.strip().upper()
    try:
        response = urlrequest.urlopen(SHEET_CSV_URL, timeout=10)
        data = response.read().decode("utf-8")
        reader = csv.DictReader(io.StringIO(data))
        for row in reader:
            sheet_key = row.get("Key", "").strip().upper()
            active = row.get("Active", "").strip().upper()
            if sheet_key == key and active in ("TRUE", "YES", "1", ""):
                return True
        return False
    except Exception:
        return False


def get_model(size):
    if size not in model_cache:
        model_cache[size] = WhisperModel(size, device="cpu", compute_type="int8")
    return model_cache[size]


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VoiceScribe</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #1a1a2e;
            color: #fff;
            min-height: 100vh;
        }
        .container { max-width: 600px; margin: 0 auto; padding: 20px; }
        h1 {
            text-align: center;
            font-size: 2.2em;
            margin: 30px 0 5px;
            background: linear-gradient(135deg, #667eea, #764ba2);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .subtitle { text-align: center; color: #888; font-size: 0.9em; margin-bottom: 25px; }
        .card {
            background: #16213e;
            border-radius: 16px;
            padding: 24px;
            margin-bottom: 16px;
        }

        /* License screen */
        #license-screen { display: flex; flex-direction: column; align-items: center; }
        #license-screen .card { width: 100%; max-width: 420px; text-align: center; margin-top: 30px; }
        #license-screen h2 { margin-bottom: 15px; font-size: 1.3em; }
        #license-screen input {
            width: 100%; padding: 14px; border-radius: 12px; border: 1px solid #333;
            background: #0f3460; color: #fff; font-size: 1.1em; text-align: center;
            margin-bottom: 10px;
        }
        #license-screen input::placeholder { color: #555; }
        .license-status { font-size: 0.9em; min-height: 20px; margin-bottom: 10px; }
        .license-status.error { color: #e74c3c; }
        .license-status.success { color: #2ecc71; }
        .request-link {
            color: #667eea; cursor: pointer; font-size: 0.85em;
            margin-top: 10px; text-decoration: underline;
        }
        .request-info {
            background: #0f3460; border-radius: 8px; padding: 12px;
            font-size: 0.85em; margin-top: 10px; display: none; text-align: left;
            line-height: 1.6;
        }

        /* Main app */
        #app-screen { display: none; }
        .settings { display: flex; gap: 12px; flex-wrap: wrap; }
        .setting-group { flex: 1; min-width: 140px; }
        .setting-group label { display: block; font-size: 0.85em; color: #aaa; margin-bottom: 6px; }
        select {
            width: 100%; padding: 10px 12px; border-radius: 10px; border: 1px solid #333;
            background: #0f3460; color: #fff; font-size: 1em;
        }
        .checkbox-row { display: flex; align-items: center; gap: 8px; margin-top: 12px; }
        .checkbox-row input { width: 18px; height: 18px; accent-color: #667eea; }
        .upload-area {
            border: 2px dashed #333; border-radius: 16px; padding: 40px;
            text-align: center; cursor: pointer; transition: all 0.3s;
        }
        .upload-area:hover, .upload-area.dragover {
            border-color: #667eea; background: rgba(102, 126, 234, 0.1);
        }
        .upload-area .icon { font-size: 3em; margin-bottom: 10px; }
        .upload-area p { color: #888; }
        .file-name { color: #667eea; font-weight: bold; margin-top: 8px; }
        #fileInput { display: none; }
        .btn {
            width: 100%; padding: 14px; border: none; border-radius: 12px;
            font-size: 1.1em; font-weight: bold; cursor: pointer;
            transition: all 0.3s; margin-top: 8px;
        }
        .btn-primary {
            background: linear-gradient(135deg, #667eea, #764ba2); color: #fff;
        }
        .btn-primary:hover { transform: translateY(-2px); opacity: 0.9; }
        .btn-primary:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
        .status { text-align: center; padding: 10px; font-size: 0.9em; color: #888; }
        .status.success { color: #2ecc71; }
        .status.error { color: #e74c3c; }
        .output-box {
            background: #0f3460; border-radius: 12px; padding: 16px;
            min-height: 120px; white-space: pre-wrap; font-size: 0.95em;
            line-height: 1.6; max-height: 300px; overflow-y: auto;
        }
        .action-btns { display: flex; gap: 10px; margin-top: 12px; }
        .btn-secondary {
            flex: 1; padding: 10px; border: 1px solid #333; border-radius: 10px;
            background: transparent; color: #fff; font-size: 0.95em; cursor: pointer;
        }
        .btn-secondary:hover { background: #0f3460; }
        .spinner {
            display: inline-block; width: 20px; height: 20px;
            border: 3px solid #fff3; border-top-color: #fff;
            border-radius: 50%; animation: spin 0.8s linear infinite;
            margin-right: 8px; vertical-align: middle;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        .powered { text-align: center; color: #333; font-size: 0.7em; margin-top: 30px; }
        @media (max-width: 480px) {
            .container { padding: 10px; }
            .card { padding: 16px; }
            h1 { font-size: 1.8em; }
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>VoiceScribe</h1>
        <p class="subtitle">Transcribe & translate voice notes in any language</p>

        <!-- LICENSE SCREEN -->
        <div id="license-screen">
            <div class="card">
                <h2>Enter your license key</h2>
                <input type="text" id="licenseKey" placeholder="VS-XXXX-XXXX-XXXX" maxlength="16">
                <div class="license-status" id="licenseStatus"></div>
                <button class="btn btn-primary" onclick="activateKey()">Activate</button>
                <div class="request-link" onclick="toggleRequestInfo()">Don't have a key? Request one</div>
                <div class="request-info" id="requestInfo">
                    Send an email to: <strong>Whitermite91@gmail.com</strong><br>
                    Subject: <strong>VoiceScribe Key Request</strong><br>
                    Include your name in the message.
                </div>
            </div>
        </div>

        <!-- MAIN APP -->
        <div id="app-screen">
            <div class="card">
                <div class="settings">
                    <div class="setting-group">
                        <label>Model</label>
                        <select id="model">
                            <option value="tiny">Tiny (fastest)</option>
                            <option value="base" selected>Base (balanced)</option>
                            <option value="small">Small (better)</option>
                        </select>
                    </div>
                    <div class="setting-group">
                        <label>Language</label>
                        <select id="language">
                            <option value="">Auto-detect</option>
                            <option value="en">English</option>
                            <option value="es">Spanish</option>
                            <option value="fr">French</option>
                            <option value="de">German</option>
                            <option value="it">Italian</option>
                            <option value="pt">Portuguese</option>
                            <option value="ru">Russian</option>
                            <option value="zh">Chinese</option>
                            <option value="ja">Japanese</option>
                            <option value="ko">Korean</option>
                            <option value="ar">Arabic</option>
                            <option value="hi">Hindi</option>
                            <option value="tr">Turkish</option>
                            <option value="tl">Tagalog</option>
                            <option value="sw">Swahili</option>
                            <option value="sv">Swedish</option>
                        </select>
                    </div>
                </div>
                <div class="checkbox-row">
                    <input type="checkbox" id="translate">
                    <label for="translate">Translate everything to English</label>
                </div>
            </div>

            <div class="card">
                <div class="upload-area" id="dropZone" onclick="document.getElementById('fileInput').click()">
                    <div class="icon">🎙️</div>
                    <p>Tap to select audio file</p>
                    <p style="font-size:0.8em;margin-top:4px">.mp3, .wav, .m4a, .ogg, .flac, .mp4</p>
                    <div class="file-name" id="fileName"></div>
                </div>
                <input type="file" id="fileInput" accept="audio/*,video/*,.mp3,.wav,.m4a,.ogg,.flac,.mp4,.webm,.aac,.wma">
            </div>

            <button class="btn btn-primary" id="transcribeBtn" onclick="transcribe()" disabled>
                Transcribe
            </button>

            <div class="status" id="status"></div>

            <div class="card" id="resultCard" style="display:none;">
                <div class="output-box" id="output"></div>
                <div class="action-btns">
                    <button class="btn-secondary" onclick="copyText()">Copy</button>
                    <button class="btn-secondary" onclick="downloadTxt()">Download .txt</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        let selectedFile = null;
        let transcriptText = '';

        // Check saved license on load
        window.onload = () => {
            const saved = localStorage.getItem('voicescribe_license');
            if (saved) {
                document.getElementById('licenseKey').value = saved;
                activateKey();
            }
        };

        function activateKey() {
            const key = document.getElementById('licenseKey').value.trim().toUpperCase();
            const status = document.getElementById('licenseStatus');
            if (!key) { status.className='license-status error'; status.textContent='Please enter a key'; return; }
            status.className='license-status'; status.textContent='Checking...';

            fetch('/validate', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({key: key})
            })
            .then(r => r.json())
            .then(data => {
                if (data.valid) {
                    localStorage.setItem('voicescribe_license', key);
                    document.getElementById('license-screen').style.display = 'none';
                    document.getElementById('app-screen').style.display = 'block';
                } else {
                    status.className = 'license-status error';
                    status.textContent = 'Invalid or expired key';
                }
            })
            .catch(() => { status.className='license-status error'; status.textContent='Connection error'; });
        }

        function toggleRequestInfo() {
            const el = document.getElementById('requestInfo');
            el.style.display = el.style.display === 'none' ? 'block' : 'none';
        }

        const fileInput = document.getElementById('fileInput');
        const dropZone = document.getElementById('dropZone');

        fileInput.addEventListener('change', e => { if(e.target.files[0]) selectFile(e.target.files[0]); });
        dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
        dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
        dropZone.addEventListener('drop', e => {
            e.preventDefault(); dropZone.classList.remove('dragover');
            if(e.dataTransfer.files[0]) selectFile(e.dataTransfer.files[0]);
        });

        function selectFile(file) {
            selectedFile = file;
            document.getElementById('fileName').textContent = file.name;
            document.getElementById('transcribeBtn').disabled = false;
        }

        async function transcribe() {
            if (!selectedFile) return;
            const btn = document.getElementById('transcribeBtn');
            const status = document.getElementById('status');
            const resultCard = document.getElementById('resultCard');

            btn.disabled = true;
            btn.innerHTML = '<span class="spinner"></span>Transcribing...';
            status.className = 'status'; status.textContent = 'Processing audio...';
            resultCard.style.display = 'none';

            const formData = new FormData();
            formData.append('file', selectedFile);
            formData.append('model', document.getElementById('model').value);
            formData.append('language', document.getElementById('language').value);
            formData.append('translate', document.getElementById('translate').checked);
            formData.append('key', localStorage.getItem('voicescribe_license') || '');

            try {
                const res = await fetch('/transcribe', { method: 'POST', body: formData });
                const data = await res.json();
                if (data.error) {
                    status.className = 'status error'; status.textContent = 'Error: ' + data.error;
                } else {
                    transcriptText = data.text;
                    document.getElementById('output').textContent = data.text;
                    resultCard.style.display = 'block';
                    const action = data.task === 'translate' ? 'Translated' : 'Transcribed';
                    status.className = 'status success';
                    status.textContent = action + ' from ' + data.language.toUpperCase();
                }
            } catch(err) {
                status.className = 'status error'; status.textContent = 'Error: ' + err.message;
            }
            btn.disabled = false; btn.innerHTML = 'Transcribe';
        }

        function copyText() {
            navigator.clipboard.writeText(transcriptText);
            document.getElementById('status').className = 'status success';
            document.getElementById('status').textContent = 'Copied to clipboard!';
        }

        function downloadTxt() {
            const blob = new Blob([transcriptText], {type:'text/plain'});
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = (selectedFile ? selectedFile.name.replace(/\\.[^.]+$/,'') : 'transcript') + '_transcript.txt';
            a.click(); URL.revokeObjectURL(a.href);
        }
    </script>
</body>
</html>
"""


@app.route('/')
def index():
    return render_template_string(HTML)


@app.route('/validate', methods=['POST'])
def validate():
    data = request.get_json()
    key = data.get('key', '')
    return jsonify({"valid": validate_key(key)})


@app.route('/transcribe', methods=['POST'])
def transcribe_audio():
    key = request.form.get('key', '')
    if not validate_key(key):
        return jsonify({"error": "Invalid license key"})

    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"})

    file = request.files['file']
    model_size = request.form.get('model', 'base')
    language = request.form.get('language', '') or None
    translate = request.form.get('translate', 'false') == 'true'

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
            file.save(tmp.name)
            tmp_path = tmp.name

        whisper_model = get_model(model_size)
        task = "translate" if translate else "transcribe"

        kwargs = {"beam_size": 5, "task": task}
        if language:
            kwargs["language"] = language

        segments, info = whisper_model.transcribe(tmp_path, **kwargs)

        full_text = ""
        for segment in segments:
            text = segment.text.strip()
            if not text:
                continue
            if all(c in '♪♫♬♩🎵🎶[](){}*#~|\\' for c in text.replace(' ', '')):
                continue
            full_text += text + " "

        os.unlink(tmp_path)

        return jsonify({
            "text": full_text.strip(),
            "language": info.language,
            "task": task
        })
    except Exception as e:
        return jsonify({"error": str(e)})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
