import os
import json
from flask import Flask, request, jsonify, render_template_string, redirect, url_for, session, send_from_directory
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import secrets
from collections import defaultdict

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('data', exist_ok=True)
os.makedirs('data/listening', exist_ok=True)

ADMIN_PASSWORD = "teacher123"

ANSWERS_FILE = "data/answers.json"
DEADLINES_FILE = "data/deadlines.json"
FEEDBACK_FILE = "data/feedback.json"
POINTS_FILE = "data/points.json"
BADGES_FILE = "data/badges.json"
LAST_VIEWED_FILE = "data/last_viewed.json"
VOCAB_FILE = "data/vocab.json"
GRAMMAR_FILE = "data/grammar.json"
READING_FILE = "data/reading.json"
LISTENING_FILE = "data/listening.json"
SPEAKING_FILE = "data/speaking.json"
PRONUNCIATION_FILE = "data/pronunciation.json"
WRITING_FILE = "data/writing.json"

def init_json(p, d):
    if not os.path.exists(p):
        with open(p, 'w') as f:
            json.dump(d, f, indent=2)

# Правильные структуры для всех файлов (с поддержкой вопросов в Reading и Listening)
init_json(VOCAB_FILE, {"type": "write_word", "data": [{"word": "tech savvy", "definition": "Skilled in digital technology"}]})
init_json(GRAMMAR_FILE, {"type": "transform", "data": [{"prompt": "Rewrite: 'They built a house.' (passive)", "expected": ""}]})
init_json(READING_FILE, {"type": "comprehension_questions", "data": {"text": "Sample text.", "questions": []}})
init_json(LISTENING_FILE, {"type": "listen_and_choose", "data": {"youtube_url": "", "audio_file": "", "questions": []}})
init_json(SPEAKING_FILE, {"type": "describe_object", "data": {"objects": ["book", "phone"], "prompt": "Describe"}})
init_json(PRONUNCIATION_FILE, {"type": "repeat_word", "data": {"items": ["thought"]}})
init_json(WRITING_FILE, {"type": "essay", "data": {"topic": "Write about English", "instructions": "150 words"}})
init_json(ANSWERS_FILE, [])
init_json(DEADLINES_FILE, {})
init_json(FEEDBACK_FILE, [])
init_json(POINTS_FILE, {})
init_json(BADGES_FILE, {})
init_json(LAST_VIEWED_FILE, {})

def load_json(p):
    with open(p, 'r') as f:
        return json.load(f)

def save_json(p, data):
    with open(p, 'w') as f:
        json.dump(data, f, indent=2)

def award_points(name, amount):
    pts = load_json(POINTS_FILE)
    pts[name] = pts.get(name, 0) + amount
    save_json(POINTS_FILE, pts)

def award_badge(name, badge):
    b = load_json(BADGES_FILE)
    if name not in b:
        b[name] = []
    if badge not in b[name]:
        b[name].append(badge)
        save_json(BADGES_FILE, b)

def check_badges(name):
    ans = load_json(ANSWERS_FILE)
    ua = [a for a in ans if a['student_name'] == name]
    if len(ua) == 1:
        award_badge(name, "First Submission")
    if len([a for a in ua if a['segment'] == 'vocabulary']) >= 5:
        award_badge(name, "Vocabulary Master")
    if len([a for a in ua if a['segment'] == 'grammar']) >= 3:
        award_badge(name, "Grammar Guru")
    if len([a for a in ua if a['segment'] == 'speaking']) >= 3:
        award_badge(name, "Speaking Star")
    deadlines = load_json(DEADLINES_FILE)
    on_time = True
    for a in ua:
        seg = a['segment']
        if seg in deadlines and deadlines[seg].get('end'):
            if datetime.fromisoformat(a['timestamp']) > datetime.fromisoformat(deadlines[seg]['end']):
                on_time = False
                break
    if on_time and len(ua) >= 3:
        award_badge(name, "Diligent Learner")
    dates = sorted(set(datetime.fromisoformat(a['timestamp']).date() for a in ua))
    maxc = 1
    cur = 1
    for i in range(1, len(dates)):
        if (dates[i] - dates[i-1]).days == 1:
            cur += 1
            maxc = max(maxc, cur)
        else:
            cur = 1
    if maxc >= 7:
        award_badge(name, "Perfect Week")

def get_leaderboard():
    pts = load_json(POINTS_FILE)
    top = sorted(pts.items(), key=lambda x: x[1], reverse=True)[:5]
    return [{"name": n, "points": p} for n, p in top]

# ------------------------------------------------------------
# СТУДЕНЧЕСКАЯ СТРАНИЦА (полная, рабочая)
# ------------------------------------------------------------
STUDENT_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>engnest</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@400;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0-beta3/css/all.min.css">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        @keyframes gradientBG { 0% { background-position: 0% 50%; } 50% { background-position: 100% 50%; } 100% { background-position: 0% 50%; } }
        body {
            background: linear-gradient(125deg, #0f172a, #0b1120, #111827);
            background-size: 200% 200%;
            animation: gradientBG 15s ease infinite;
            font-family: 'Inter', sans-serif;
            color: #f1f5f9;
            padding: 2rem 1.5rem;
            min-height: 100vh;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .logo-area { text-align: center; margin-bottom: 2rem; }
        .logo-text { font-family: 'Outfit', sans-serif; font-size: 3rem; font-weight: 800; color: #eab308; letter-spacing: -0.5px; }
        .logo-sub { font-size: 0.75rem; color: #94a3b8; }
        .name-card {
            background: rgba(15,23,42,0.5);
            backdrop-filter: blur(16px);
            border-radius: 2rem;
            padding: 0.8rem 1.5rem;
            margin: 1rem 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 1rem;
        }
        .name-card input { background: #0f172a; border: 1px solid #3b82f6; border-radius: 2rem; padding: 0.5rem 1rem; width: 250px; color: white; }
        .points { background: #eab308; color: #0f172a; padding: 0.3rem 1rem; border-radius: 2rem; font-weight: bold; }
        .segments { display: flex; flex-wrap: wrap; gap: 1rem; justify-content: center; margin: 1.5rem 0; }
        .segment-card {
            background: rgba(15,23,42,0.5);
            backdrop-filter: blur(12px);
            border-radius: 1.5rem;
            padding: 0.8rem;
            width: 110px;
            text-align: center;
            border: 1px solid rgba(59,130,246,0.4);
            position: relative;
            cursor: pointer;
            transition: 0.2s;
        }
        .segment-card i { font-size: 1.8rem; margin-bottom: 0.3rem; background: linear-gradient(135deg, #c084fc, #3b82f6); -webkit-background-clip: text; background-clip: text; color: transparent; }
        .segment-card h2 { font-size: 0.9rem; }
        .segment-card.active { border-color: #eab308; background: rgba(234,179,8,0.12); }
        .segment-card.disabled { opacity: 0.4; filter: grayscale(0.3); cursor: not-allowed; pointer-events: none; }
        .deadline-indicator { position: absolute; top: 5px; right: 5px; width: 10px; height: 10px; border-radius: 50%; }
        .status-green { background-color: #22c55e; }
        .status-red { background-color: #ef4444; }
        .status-gray { background-color: #6b7280; }
        .unread-dot { position: absolute; top: -4px; right: -4px; width: 12px; height: 12px; background-color: #22c55e; border-radius: 50%; border: 2px solid #0f172a; }
        .content-panel {
            background: rgba(15,25,45,0.6);
            backdrop-filter: blur(20px);
            border-radius: 2rem;
            padding: 1.5rem;
            margin-top: 1.5rem;
            border: 1px solid rgba(59,130,246,0.3);
            display: none;
        }
        .content-panel.active-panel { display: block; animation: fadeSlideUp 0.4s ease; }
        @keyframes fadeSlideUp { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        .section-title { font-size: 1.4rem; font-weight: 700; border-left: 5px solid #eab308; padding-left: 1rem; margin-bottom: 1.5rem; }
        .task-card { background: #0f172a; border-radius: 1rem; padding: 1rem; margin-bottom: 1rem; border: 1px solid #2d3e5e; }
        input, textarea, select { background: #0f172a; border: 1px solid #3b82f6; border-radius: 0.8rem; padding: 0.5rem; color: white; width: 100%; margin: 0.5rem 0; }
        button, .submit-btn { background: linear-gradient(95deg, #3b82f6, #6366f1); border: none; border-radius: 2rem; padding: 0.5rem 1rem; font-weight: 600; color: white; cursor: pointer; }
        .submit-btn { background: linear-gradient(95deg, #10b981, #059669); width: 100%; margin-top: 1rem; }
        .record-controls { display: flex; gap: 1rem; justify-content: center; margin: 1rem 0; }
        iframe { width: 100%; border-radius: 1rem; margin-bottom: 1rem; }
        .leaderboard-card { background: rgba(15,23,42,0.8); backdrop-filter: blur(20px); border-radius: 1.5rem; padding: 1rem; margin-bottom: 1.5rem; border: 1px solid #3b82f6; }
        .leaderboard-card h3 { font-size: 1.2rem; margin-bottom: 0.8rem; display: flex; align-items: center; gap: 0.5rem; }
        .leaderboard-card table { width: 100%; border-collapse: collapse; }
        .leaderboard-card th, .leaderboard-card td { padding: 0.5rem; text-align: left; border-bottom: 1px solid #334155; }
        .leaderboard-card th { color: #eab308; }
        .badges-card { background: rgba(15,23,42,0.8); backdrop-filter: blur(20px); border-radius: 1.5rem; padding: 1rem; margin-bottom: 1.5rem; border: 1px solid #eab308; }
        .badges-card h3 { font-size: 1.2rem; margin-bottom: 0.8rem; display: flex; align-items: center; gap: 0.5rem; }
        .badge-list { display: flex; flex-wrap: wrap; gap: 0.6rem; }
        .badge-item { background: #2d3748; border-radius: 2rem; padding: 0.3rem 0.8rem; font-size: 0.75rem; font-weight: 500; color: #eab308; border-left: 3px solid #eab308; }
        .teacher-comment { background: #1e2a44; border-radius: 1rem; padding: 0.8rem; margin-bottom: 0.8rem; border-left: 4px solid #eab308; }
        @media (max-width: 700px) { body { padding: 1rem; } .segment-card { width: 90px; } }
    </style>
</head>
<body>
<div class="container">
    <div class="logo-area">
        <div class="logo-text">engnest</div>
        <div class="logo-sub">homework for English learners</div>
    </div>
    <div class="name-card">
        <i class="fas fa-user-astronaut"></i>
        <input type="text" id="studentName" placeholder="Your full name">
        <div class="points" id="pointsDisplay">Points: 0</div>
    </div>
    <div class="segments" id="segmentsContainer"></div>
    <div id="dynamicPanels"></div>
</div>

<script>
    let periods = {}, vocab = null, grammar = null, reading = null, listening = null, speaking = null, pronunciation = null, writing = null;
    let allFeedback = [], points = 0, badges = [], leaderboard = [], lastViewed = 0, newFeedback = false;
    let audioBlob = null, currentSpeakingObject = "", currentPronunciationWord = "";

    function getStatus(key) {
        if (!periods[key]) return "active";
        const p = periods[key];
        const now = new Date();
        if (p.start && new Date(p.start) > now) return "not_started";
        if (p.end && new Date(p.end) < now) return "expired";
        return "active";
    }

    async function fetchData() {
        const name = document.getElementById("studentName").value.trim();
        if (!name) return;
        const res = await fetch(`/api/student-data?name=${encodeURIComponent(name)}`);
        const data = await res.json();
        periods = data.periods;
        vocab = data.vocab; grammar = data.grammar; reading = data.reading; listening = data.listening;
        speaking = data.speaking; pronunciation = data.pronunciation; writing = data.writing;
        allFeedback = data.feedback; points = data.points; badges = data.badges; leaderboard = data.leaderboard; lastViewed = data.lastViewed;
        newFeedback = allFeedback.some(fb => fb.student === name && new Date(fb.timestamp) > new Date(lastViewed));
        renderSegments();
        renderPanels();
        renderLeaderboard();
        renderBadges();
        updatePoints();
    }

    function updatePoints() { document.getElementById("pointsDisplay").innerText = `Points: ${points}`; }
    function renderLeaderboard() {
        let html = '<div class="leaderboard-card"><h3>🏆 Class Top 5</h3><tr><th>Rank</th><th>Student</th><th>Points</th></tr>';
        leaderboard.forEach((item, idx) => { html += `<tr><td>${idx+1}</td><td>${item.name}</td><td>${item.points}</td></tr>`; });
        html += '</table></div>';
        const old = document.querySelector('.leaderboard-card');
        if (old) old.remove();
        document.getElementById("segmentsContainer").insertAdjacentHTML('afterend', html);
    }
    function renderBadges() {
        let html = '<div class="badges-card"><h3>🏅 Your Badges</h3><div class="badge-list">';
        badges.forEach(b => { html += `<span class="badge-item">🏅 ${b}</span>`; });
        html += '</div></div>';
        const old = document.querySelector('.badges-card');
        if (old) old.remove();
        document.getElementById("segmentsContainer").insertAdjacentHTML('afterend', html);
    }

    function renderSegments() {
        const list = ["Vocabulary","Grammar","Speaking","Reading","Listening","Pronunciation","Writing","Feedback"];
        const container = document.getElementById("segmentsContainer");
        container.innerHTML = "";
        list.forEach(seg => {
            const key = seg.toLowerCase();
            const status = getStatus(key);
            const card = document.createElement("div");
            card.className = "segment-card";
            if (status !== "active") card.classList.add("disabled");
            card.setAttribute("data-panel", key);
            let icon = "fa-book-open";
            if (seg === "Grammar") icon = "fa-code";
            else if (seg === "Speaking") icon = "fa-microphone-alt";
            else if (seg === "Reading") icon = "fa-book-open";
            else if (seg === "Listening") icon = "fa-headphones";
            else if (seg === "Pronunciation") icon = "fa-microphone";
            else if (seg === "Writing") icon = "fa-pen-fancy";
            else if (seg === "Feedback") icon = "fa-comment-dots";
            card.innerHTML = `<i class="fas ${icon}"></i><h2>${seg}</h2>`;
            let color = "";
            if (status === "active") color = "green";
            else if (status === "expired") color = "red";
            else if (status === "not_started") color = "gray";
            if (color) {
                const ind = document.createElement("div");
                ind.className = `deadline-indicator status-${color}`;
                card.appendChild(ind);
            }
            if (seg === "Feedback" && newFeedback) {
                const dot = document.createElement("div");
                dot.className = "unread-dot";
                card.appendChild(dot);
            }
            container.appendChild(card);
        });
        attachClick();
        const first = document.querySelector(".segment-card:not(.disabled)");
        if (first) first.click();
    }

    function attachClick() {
        document.querySelectorAll(".segment-card").forEach(card => {
            card.onclick = () => {
                if (card.classList.contains("disabled")) { alert("Not available"); return; }
                const panelId = card.dataset.panel;
                document.querySelectorAll(".content-panel").forEach(p => p.classList.remove("active-panel"));
                const panel = document.getElementById(`panel-${panelId}`);
                if (panel) panel.classList.add("active-panel");
                document.querySelectorAll(".segment-card").forEach(c => c.classList.remove("active"));
                card.classList.add("active");
                if (panelId === "reading") renderReading();
                if (panelId === "listening") renderListening();
                if (panelId === "pronunciation") renderPronunciation();
                if (panelId === "speaking") renderSpeaking();
                if (panelId === "writing") renderWriting();
                if (panelId === "feedback") { renderFeedback(); markFeedbackRead(); }
                if (panelId === "vocabulary") renderVocabulary();
                if (panelId === "grammar") renderGrammar();
            };
        });
    }

    async function markFeedbackRead() {
        const name = document.getElementById("studentName").value.trim();
        if (!name) return;
        await fetch("/api/mark-feedback-read", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
        newFeedback = false;
        const dot = document.querySelector('.segment-card[data-panel="feedback"] .unread-dot');
        if (dot) dot.remove();
    }

    function renderVocabulary() {
        const container = document.getElementById("vocabContainer");
        if (!vocab || !vocab.data) { container.innerHTML = "<div class='task-card'>No task</div>"; return; }
        const type = vocab.type;
        const data = vocab.data;
        let html = "";
        if (type === "write_word") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${item.definition}</div><input type="text" class="vocab-answer" data-idx="${i}" placeholder="Your answer..."></div>`; });
        } else if (type === "match") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>Word: <strong>${item.word}</strong></div><select class="vocab-answer" data-idx="${i}"><option value="">-- Choose --${data.map((opt, j) => `<option value="${j}">${opt.definition}</option>`).join('')}</select></div>`; });
        } else if (type === "multiple_choice") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${item.question}</div><select class="vocab-answer" data-idx="${i}"><option value="">-- Choose --${item.options.map(opt => `<option value="${opt}">${opt}</option>`).join('')}</select></div>`; });
        } else if (type === "fill_blank") {
            data.forEach((item, i) => { html += `<div class="task-card"><div>${item.sentence}</div><input type="text" class="vocab-answer" data-idx="${i}" placeholder="Your answer..."></div>`; });
        }
        container.innerHTML = html;
    }
    function renderGrammar() {
        const container = document.getElementById("grammarContainer");
        if (!grammar || !grammar.data) { container.innerHTML = "<div class='task-card'>No task</div>"; return; }
        const type = grammar.type;
        const items = grammar.data;
        let html = "";
        items.forEach((item, i) => {
            if (type === "transform") html += `<div class="task-card"><div>${item.prompt}</div><textarea class="grammar-answer" data-idx="${i}" rows="2"></textarea></div>`;
            else if (type === "multiple_choice") html += `<div class="task-card"><div>${item.prompt}</div><select class="grammar-answer" data-idx="${i}"><option value="">-- Choose --${item.options.split('|').map(opt => `<option value="${opt}">${opt}</option>`).join('')}</select></div>`;
            else if (type === "fill_blank") html += `<div class="task-card"><div>${item.prompt}</div><input type="text" class="grammar-answer" data-idx="${i}" placeholder="Your answer..."></div>`;
            else if (type === "error_correction") html += `<div class="task-card"><div>${item.prompt}</div><textarea class="grammar-answer" data-idx="${i}" rows="2"></textarea></div>`;
        });
        container.innerHTML = html;
    }
    function renderReading() {
        const container = document.getElementById("readingContainer");
        if (!reading || !reading.data) { container.innerHTML = "<div class='task-card'>No reading task yet.</div>"; return; }
        const data = reading.data;
        let html = `<div class="reading-text">${data.text || ''}</div>`;
        if (data.questions && data.questions.length) {
            data.questions.forEach((q, i) => {
                html += `<div class="task-card"><div>${q.text}</div>`;
                if (q.options && q.options.length) html += `<select class="reading-answer" data-idx="${i}"><option value="">-- Choose --${q.options.map(opt => `<option value="${opt}">${opt}</option>`).join('')}</select>`;
                else html += `<input type="text" class="reading-answer" data-idx="${i}" placeholder="Your answer...">`;
                html += `</div>`;
            });
        } else { html += "<div class='task-card'>No questions added.</div>"; }
        container.innerHTML = html;
    }
    function renderListening() {
        const container = document.getElementById("listeningContainer");
        if (!listening || !listening.data) { container.innerHTML = "<div class='task-card'>No listening task yet.</div>"; return; }
        const data = listening.data;
        let html = "";
        if (data.youtube_url) {
            const video_id = data.youtube_url.match(/(?:youtube\\.com\\/watch\\?v=|youtu\\.be\\/)([^&]+)/);
            if (video_id) html += `<iframe src="https://www.youtube.com/embed/${video_id[1]}" frameborder="0" allowfullscreen style="width:100%; border-radius:1rem; margin-bottom:1rem;"></iframe>`;
            else html += `<p>Invalid YouTube URL</p>`;
        } else if (data.audio_file) {
            html += `<audio controls src="/uploads/listening/${data.audio_file}" style="width:100%; margin-bottom:1rem;"></audio>`;
        } else {
            html += `<p>No audio/video provided.</p>`;
        }
        if (listening.type === "listen_and_choose") {
            if (data.questions && data.questions.length) {
                data.questions.forEach((q, i) => {
                    html += `<div class="task-card"><div>${q.question}</div><select class="listening-answer" data-idx="${i}"><option value="">-- Choose --${q.options.map(opt => `<option value="${opt}">${opt}</option>`).join('')}</select></div>`;
                });
            } else { html += "<div class='task-card'>No questions added.</div>"; }
        } else {
            html += `<textarea class="listening-answer" rows="5" placeholder="Fill in the blanks...">${data.fill_text || ''}</textarea>`;
        }
        container.innerHTML = html;
    }
    function renderSpeaking() {
        const container = document.getElementById("speakingContainer");
        if (!speaking || !speaking.data) { container.innerHTML = "<div>No task</div>"; return; }
        const data = speaking.data;
        if (speaking.type === "describe_object") {
            const objects = data.objects || ["book"];
            currentSpeakingObject = objects[Math.floor(Math.random() * objects.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Your random object:</strong> ${currentSpeakingObject}</p><p>${data.prompt}</p><div class="record-controls"><button id="speakingStart">Start</button><button id="speakingStop" disabled>Stop</button><button id="speakingPlay" disabled>Play</button></div><audio id="speakingAudio" controls style="display:none;"></audio><div id="speakingFeedback"></div></div>`;
            setupSpeakingRecord();
        } else {
            container.innerHTML = `<div class="task-card"><p>Answer the question:</p><textarea id="speakingAnswer" rows="4"></textarea></div>`;
        }
    }
    function renderPronunciation() {
        const container = document.getElementById("pronunciationContainer");
        if (!pronunciation || !pronunciation.data) { container.innerHTML = "<div>No task</div>"; return; }
        const data = pronunciation.data;
        if (pronunciation.type === "repeat_word") {
            const words = data.items || ["example"];
            currentPronunciationWord = words[Math.floor(Math.random() * words.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Say the word:</strong> ${currentPronunciationWord}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        } else if (pronunciation.type === "read_sentence") {
            container.innerHTML = `<div class="task-card"><p><strong>Read the sentence:</strong> ${data.sentence}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        } else if (pronunciation.type === "minimal_pairs") {
            const pair = data.items[Math.floor(Math.random() * data.items.length)];
            container.innerHTML = `<div class="task-card"><p><strong>Pronounce both words:</strong> ${pair}</p><div class="record-controls"><button id="pronStart">Start</button><button id="pronStop" disabled>Stop</button><button id="pronPlay" disabled>Play</button></div><audio id="pronAudio" controls style="display:none;"></audio><div id="pronFeedback"></div></div>`;
            setupPronunciationRecord();
        }
    }
    function renderWriting() {
        const container = document.getElementById("writingContainer");
        if (!writing || !writing.data) { container.innerHTML = "<div>No task</div>"; return; }
        const data = writing.data;
        container.innerHTML = `<div class="task-card"><p><strong>Topic:</strong> ${data.topic}</p><p>${data.instructions}</p><textarea id="writingAnswer" rows="8"></textarea></div>`;
    }
    function renderFeedback() {
        const container = document.getElementById("feedbackContainer");
        if (!allFeedback.length) { container.innerHTML = "<div>No feedback</div>"; return; }
        let html = "";
        allFeedback.forEach(fb => { html += `<div class="teacher-comment"><div><strong>${fb.segment}</strong> · ${fb.timestamp.slice(0,16)}</div><div>${fb.comment}</div>${fb.score ? `<span>Score: ${fb.score}/10</span>` : ''}</div>`; });
        container.innerHTML = html;
    }

    let mediaRecorder, audioChunks;
    function setupSpeakingRecord() {
        const start = document.getElementById("speakingStart"), stop = document.getElementById("speakingStop"), play = document.getElementById("speakingPlay"), audio = document.getElementById("speakingAudio"), feed = document.getElementById("speakingFeedback");
        if (!start) return;
        start.onclick = async () => {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
            mediaRecorder.onstop = () => {
                audioBlob = new Blob(audioChunks, { type: "audio/webm" });
                const url = URL.createObjectURL(audioBlob);
                audio.src = url; audio.style.display = "block"; play.disabled = false; feed.innerHTML = "Ready.";
                stream.getTracks().forEach(t=>t.stop());
            };
            mediaRecorder.start(); start.disabled = true; stop.disabled = false; play.disabled = true; feed.innerHTML = "Recording...";
        };
        stop.onclick = () => { if(mediaRecorder && mediaRecorder.state !== "inactive") { mediaRecorder.stop(); start.disabled = false; stop.disabled = true; } };
        play.onclick = () => { if(audio.src) audio.play(); };
        window.speakingBlob = () => audioBlob;
    }
    function setupPronunciationRecord() {
        const start = document.getElementById("pronStart"), stop = document.getElementById("pronStop"), play = document.getElementById("pronPlay"), audio = document.getElementById("pronAudio"), feed = document.getElementById("pronFeedback");
        if (!start) return;
        start.onclick = async () => {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];
            mediaRecorder.ondataavailable = e => audioChunks.push(e.data);
            mediaRecorder.onstop = () => {
                audioBlob = new Blob(audioChunks, { type: "audio/webm" });
                const url = URL.createObjectURL(audioBlob);
                audio.src = url; audio.style.display = "block"; play.disabled = false; feed.innerHTML = "Ready.";
                stream.getTracks().forEach(t=>t.stop());
            };
            mediaRecorder.start(); start.disabled = true; stop.disabled = false; play.disabled = true; feed.innerHTML = "Recording...";
        };
        stop.onclick = () => { if(mediaRecorder && mediaRecorder.state !== "inactive") { mediaRecorder.stop(); start.disabled = false; stop.disabled = true; } };
        play.onclick = () => { if(audio.src) audio.play(); };
        window.pronBlob = () => audioBlob;
    }

    function checkDeadline(seg) {
        if (periods[seg] && periods[seg].end && new Date(periods[seg].end) < new Date()) {
            alert(`Deadline for ${seg} has passed.`);
            return false;
        }
        return true;
    }

    async function submitSegment(segment, payload) {
        const name = document.getElementById("studentName").value.trim();
        if (!name) { alert("Enter your name"); return; }
        const res = await fetch("/api/submit", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ student_name: name, segment, payload })
        });
        if (res.ok) { alert(`${segment} submitted!`); fetchData(); }
        else alert("Error");
    }
    async function submitVocab() { if (!checkDeadline("vocabulary")) return; let answers = [...document.querySelectorAll(".vocab-answer")].map(el => el.value); await submitSegment("vocabulary", { type: vocab.type, answers }); }
    async function submitGrammar() { if (!checkDeadline("grammar")) return; let answers = [...document.querySelectorAll(".grammar-answer")].map(el => el.value); await submitSegment("grammar", { type: grammar.type, answers }); }
    async function submitReading() { if (!checkDeadline("reading")) return; let answers = [...document.querySelectorAll(".reading-answer")].map(el => el.value); await submitSegment("reading", { type: reading.type, answers }); }
    async function submitListening() { if (!checkDeadline("listening")) return; let answers = [...document.querySelectorAll(".listening-answer")].map(el => el.value); await submitSegment("listening", { type: listening.type, answers }); }
    async function submitSpeaking() { if (!checkDeadline("speaking")) return; const blob = window.speakingBlob?.(); if (!blob) { alert("Record first."); return; } const name = document.getElementById("studentName").value.trim(); const formData = new FormData(); formData.append("segment", "speaking"); formData.append("student_name", name); formData.append("speaking_app", currentSpeakingObject); formData.append("speaking_type", speaking.type); formData.append("audio", blob, "speaking.webm"); const res = await fetch("/api/submit-audio", { method: "POST", body: formData }); if (res.ok) alert("Speaking submitted"); else alert("Error"); await fetchData(); }
    async function submitPronunciation() { if (!checkDeadline("pronunciation")) return; const blob = window.pronBlob?.(); if (!blob) { alert("Record first."); return; } const name = document.getElementById("studentName").value.trim(); const formData = new FormData(); formData.append("segment", "pronunciation"); formData.append("student_name", name); formData.append("pronunciation_word", currentPronunciationWord); formData.append("pronunciation_type", pronunciation.type); formData.append("audio", blob, "pronunciation.webm"); const res = await fetch("/api/submit-audio", { method: "POST", body: formData }); if (res.ok) alert("Pronunciation submitted"); else alert("Error"); await fetchData(); }
    async function submitWriting() { if (!checkDeadline("writing")) return; const text = document.getElementById("writingAnswer")?.value.trim() || ""; await submitSegment("writing", { type: writing.type, text }); }

    function renderPanels() {
        const container = document.getElementById("dynamicPanels");
        container.innerHTML = `
            <div id="panel-vocabulary" class="content-panel"><div class="section-title">Vocabulary</div><div id="vocabContainer"></div><button id="submitVocab" class="submit-btn">Submit Vocabulary</button></div>
            <div id="panel-grammar" class="content-panel"><div class="section-title">Grammar</div><div id="grammarContainer"></div><button id="submitGrammar" class="submit-btn">Submit Grammar</button></div>
            <div id="panel-speaking" class="content-panel"><div class="section-title">Speaking</div><div id="speakingContainer"></div><button id="submitSpeaking" class="submit-btn">Submit Speaking</button></div>
            <div id="panel-reading" class="content-panel"><div class="section-title">Reading</div><div id="readingContainer"></div><button id="submitReading" class="submit-btn">Submit Reading</button></div>
            <div id="panel-listening" class="content-panel"><div class="section-title">Listening</div><div id="listeningContainer"></div><button id="submitListening" class="submit-btn">Submit Listening</button></div>
            <div id="panel-pronunciation" class="content-panel"><div class="section-title">Pronunciation</div><div id="pronunciationContainer"></div><button id="submitPronunciation" class="submit-btn">Submit Pronunciation</button></div>
            <div id="panel-writing" class="content-panel"><div class="section-title">Writing</div><div id="writingContainer"></div><button id="submitWriting" class="submit-btn">Submit Writing</button></div>
            <div id="panel-feedback" class="content-panel"><div class="section-title">Feedback</div><div id="feedbackContainer"></div></div>
        `;
        document.getElementById("submitVocab").onclick = submitVocab;
        document.getElementById("submitGrammar").onclick = submitGrammar;
        document.getElementById("submitSpeaking").onclick = submitSpeaking;
        document.getElementById("submitReading").onclick = submitReading;
        document.getElementById("submitListening").onclick = submitListening;
        document.getElementById("submitPronunciation").onclick = submitPronunciation;
        document.getElementById("submitWriting").onclick = submitWriting;
    }

    document.getElementById("studentName").addEventListener("input", () => { fetchData(); });
    fetchData();
</script>
</body>
</html>
"""

# ------------------------------------------------------------
# АДМИН-ПАНЕЛЬ (с добавлением вопросов в Reading и Listening)
# ------------------------------------------------------------
ADMIN_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>engnest admin</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { background: #0f172a; color: #e2e8f0; font-family: system-ui; padding: 2rem; }
        h1, h2 { color: #eab308; margin-bottom: 1rem; }
        .card { background: #1e293b; border-radius: 1rem; padding: 1.5rem; margin-bottom: 2rem; }
        input, textarea, select { background: #0f172a; border: 1px solid #3b82f6; border-radius: 0.5rem; padding: 0.5rem; color: white; width: 100%; margin-bottom: 0.8rem; }
        button { background: #3b82f6; border: none; border-radius: 2rem; padding: 0.5rem 1rem; cursor: pointer; color: white; }
        table { width: 100%; border-collapse: collapse; margin-top: 1rem; }
        th, td { border: 1px solid #334155; padding: 0.5rem; text-align: left; }
        .period-group { display: flex; gap: 1rem; margin-bottom: 0.8rem; align-items: center; }
        .period-group label { width: 120px; }
        .flex-row { display: flex; gap: 0.5rem; margin-bottom: 0.5rem; flex-wrap: wrap; align-items: center; }
        .question-item { border: 1px solid #334155; margin-bottom: 1rem; padding: 0.5rem; border-radius: 0.5rem; }
    </style>
</head>
<body>
    <h1>engnest admin dashboard</h1>
    <p><a href="/admin/logout" style="color:#eab308;">Logout</a></p>

    <div class="card">
        <h2>Set Activity Periods for Each Segment</h2>
        <form method="post" action="/admin/set-periods">
            {% for seg in segments %}
            <div class="period-group">
                <label>{{ seg|capitalize }}:</label>
                <input type="datetime-local" name="start_{{ seg }}" value="{{ periods.get(seg, {}).get('start', '') }}">
                <input type="datetime-local" name="end_{{ seg }}" value="{{ periods.get(seg, {}).get('end', '') }}">
            </div>
            {% endfor %}
            <button type="submit">Save Periods</button>
        </form>
    </div>

    <div class="card">
        <h2>Vocabulary</h2>
        <form method="post" action="/admin/save-vocab">
            <select name="vocab_type">
                <option value="write_word" {% if vocab.type == 'write_word' %}selected{% endif %}>Write word</option>
                <option value="match" {% if vocab.type == 'match' %}selected{% endif %}>Match</option>
                <option value="multiple_choice" {% if vocab.type == 'multiple_choice' %}selected{% endif %}>Multiple choice</option>
                <option value="fill_blank" {% if vocab.type == 'fill_blank' %}selected{% endif %}>Fill blank</option>
            </select>
            <div id="vocabItems">
                {% for item in vocab.data %}
                <div class="flex-row">
                    <input type="text" name="vocab_word[]" value="{{ item.word }}" placeholder="Word" style="flex:2;">
                    <input type="text" name="vocab_definition[]" value="{{ item.definition }}" placeholder="Definition" style="flex:3;">
                    <button type="button" onclick="this.parentElement.remove()">Remove</button>
                </div>
                {% endfor %}
            </div>
            <button type="button" onclick="addVocabItem()">Add item</button>
            <button type="submit">Save Vocabulary</button>
        </form>
    </div>

    <div class="card">
        <h2>Grammar</h2>
        <form method="post" action="/admin/save-grammar">
            <select name="grammar_type">
                <option value="transform" {% if grammar.type == 'transform' %}selected{% endif %}>Transform</option>
                <option value="multiple_choice" {% if grammar.type == 'multiple_choice' %}selected{% endif %}>Multiple choice</option>
                <option value="fill_blank" {% if grammar.type == 'fill_blank' %}selected{% endif %}>Fill blank</option>
                <option value="error_correction" {% if grammar.type == 'error_correction' %}selected{% endif %}>Error correction</option>
            </select>
            <div id="grammarItems">
                {% for item in grammar.data %}
                <div class="flex-row">
                    <textarea name="grammar_prompt[]" rows="2" placeholder="Prompt" style="flex:2;">{{ item.prompt }}</textarea>
                    <input type="text" name="grammar_expected[]" value="{{ item.expected }}" placeholder="Expected answer" style="flex:1;">
                    <button type="button" onclick="this.parentElement.remove()">Remove</button>
                </div>
                {% endfor %}
            </div>
            <button type="button" onclick="addGrammarItem()">Add item</button>
            <button type="submit">Save Grammar</button>
        </form>
    </div>

    <!-- READING с вопросами -->
    <div class="card">
        <h2>Reading</h2>
        <form method="post" action="/admin/save-reading">
            <select name="reading_type">
                <option value="comprehension_questions" {% if reading.type == 'comprehension_questions' %}selected{% endif %}>Comprehension questions</option>
                <option value="true_false_not_given" {% if reading.type == 'true_false_not_given' %}selected{% endif %}>True/False/Not Given</option>
                <option value="matching_headings" {% if reading.type == 'matching_headings' %}selected{% endif %}>Matching headings</option>
                <option value="gap_fill" {% if reading.type == 'gap_fill' %}selected{% endif %}>Gap fill</option>
            </select>
            <textarea name="reading_text" rows="3">{{ reading.data.text }}</textarea>
            <h3>Questions</h3>
            <div id="readingQuestions">
                {% for q in reading.data.questions %}
                <div class="question-item">
                    <input type="text" name="reading_q_text[]" value="{{ q.text }}" placeholder="Question text" style="width:100%">
                    <input type="text" name="reading_q_expected[]" value="{{ q.expected or '' }}" placeholder="Expected answer">
                    <button type="button" onclick="this.parentElement.remove()">Remove</button>
                </div>
                {% endfor %}
            </div>
            <button type="button" onclick="addReadingQuestion()">Add question</button>
            <button type="submit">Save Reading</button>
        </form>
    </div>

    <!-- LISTENING с вопросами для listen_and_choose -->
    <div class="card">
        <h2>Listening</h2>
        <form method="post" action="/admin/save-listening" enctype="multipart/form-data">
            <select name="listening_type">
                <option value="listen_and_choose" {% if listening.type == 'listen_and_choose' %}selected{% endif %}>Listen and choose</option>
                <option value="listen_and_fill" {% if listening.type == 'listen_and_fill' %}selected{% endif %}>Listen and fill</option>
            </select>
            <input type="text" name="youtube_url" placeholder="YouTube URL" value="{{ listening.data.youtube_url }}">
            <input type="file" name="audio_file" accept="audio/*">
            <div id="listenFillArea" style="{% if listening.type != 'listen_and_fill' %}display:none;{% endif %}">
                <textarea name="listening_fill_text" rows="4" placeholder="Text with blanks (use ____)">{{ listening.data.fill_text or '' }}</textarea>
            </div>
            <div id="listenChoiceArea" style="{% if listening.type == 'listen_and_fill' %}display:none;{% endif %}">
                <h3>Questions (for listen_and_choose)</h3>
                <div id="listeningQuestions">
                    {% for q in listening.data.questions %}
                    <div class="question-item">
                        <input type="text" name="listening_q_text[]" value="{{ q.question }}" placeholder="Question text" style="width:100%">
                        <input type="text" name="listening_q_options[]" value="{{ q.options|join(',') if q.options else '' }}" placeholder="Options (comma separated)">
                        <input type="text" name="listening_q_answer[]" value="{{ q.correct or '' }}" placeholder="Correct answer">
                        <button type="button" onclick="this.parentElement.remove()">Remove</button>
                    </div>
                    {% endfor %}
                </div>
                <button type="button" onclick="addListeningQuestion()">Add question</button>
            </div>
            <button type="submit">Save Listening</button>
        </form>
    </div>

    <div class="card">
        <h2>Speaking</h2>
        <form method="post" action="/admin/save-speaking">
            <select name="speaking_type">
                <option value="describe_object" {% if speaking.type == 'describe_object' %}selected{% endif %}>Describe object</option>
                <option value="answer_questions" {% if speaking.type == 'answer_questions' %}selected{% endif %}>Answer questions</option>
            </select>
            <input type="text" name="speaking_prompt" value="{{ speaking.data.prompt }}" placeholder="Prompt">
            <div id="speakingItemsArea">
                <div id="speakingItems">
                    {% if speaking.type == 'describe_object' %}
                        {% for obj in speaking.data.objects %}
                        <div class="flex-row"><input type="text" name="speaking_object[]" value="{{ obj }}"><button type="button" onclick="this.parentElement.remove()">Remove</button></div>
                        {% endfor %}
                    {% elif speaking.type == 'answer_questions' %}
                        {% for q in speaking.data.questions %}
                        <div class="flex-row"><input type="text" name="speaking_question[]" value="{{ q }}"><button type="button" onclick="this.parentElement.remove()">Remove</button></div>
                        {% endfor %}
                    {% endif %}
                </div>
                <button type="button" onclick="addSpeakingItem()">Add item/question</button>
            </div>
            <button type="submit">Save Speaking</button>
        </form>
    </div>

    <div class="card">
        <h2>Pronunciation</h2>
        <form method="post" action="/admin/save-pronunciation">
            <select name="pronunciation_type">
                <option value="repeat_word" {% if pronunciation.type == 'repeat_word' %}selected{% endif %}>Repeat word</option>
                <option value="read_sentence" {% if pronunciation.type == 'read_sentence' %}selected{% endif %}>Read sentence</option>
                <option value="minimal_pairs" {% if pronunciation.type == 'minimal_pairs' %}selected{% endif %}>Minimal pairs</option>
            </select>
            <textarea name="pron_sentence" rows="2">{{ pronunciation.data.sentence or '' }}</textarea>
            <div id="pronItemsArea">
                <div id="pronunciationItems">
                    {% if pronunciation.type == 'repeat_word' %}
                        {% for w in pronunciation.data.items %}
                        <div class="flex-row"><input type="text" name="pron_word[]" value="{{ w }}"><button type="button" onclick="this.parentElement.remove()">Remove</button></div>
                        {% endfor %}
                    {% elif pronunciation.type == 'minimal_pairs' %}
                        {% for pair in pronunciation.data.items %}
                        <div class="flex-row"><input type="text" name="pron_pair[]" value="{{ pair }}"><button type="button" onclick="this.parentElement.remove()">Remove</button></div>
                        {% endfor %}
                    {% endif %}
                </div>
                <button type="button" onclick="addPronunciationItem()">Add item</button>
            </div>
            <button type="submit">Save Pronunciation</button>
        </form>
    </div>

    <div class="card">
        <h2>Writing</h2>
        <form method="post" action="/admin/save-writing">
            <select name="writing_type">
                <option value="essay" {% if writing.type == 'essay' %}selected{% endif %}>Essay</option>
                <option value="letter" {% if writing.type == 'letter' %}selected{% endif %}>Letter</option>
            </select>
            <input type="text" name="writing_topic" value="{{ writing.data.topic }}" placeholder="Topic">
            <textarea name="writing_instructions" rows="2">{{ writing.data.instructions }}</textarea>
            <button type="submit">Save Writing</button>
        </form>
    </div>

    <div class="card">
        <h2>Student Answers & Feedback</h2>
        <div style="overflow-x:auto;">
            <table>
                <thead><tr><th>Time</th><th>Student</th><th>Segment</th><th>Details</th><th>Audio</th><th>Score</th><th>Comment</th></tr></thead>
                <tbody>
                {% for a in answers %}
                <tr>
                    <td>{{ a.timestamp[:16] }}</td>
                    <td>{{ a.student_name }}</td>
                    <td>{{ a.segment }}</td>
                    <td>{{ a.answers or a.text or a.word or a.speaking_app }}</td>
                    <td>{% if a.audio_file %}<a href="/uploads/{{ a.audio_file }}">Play</a>{% endif %}</td>
                    <td>
                        <form method="post" action="/admin/add-feedback" style="display:flex; gap:0.5rem; align-items:center; flex-wrap:wrap;">
                            <input type="hidden" name="answer_id" value="{{ loop.index0 }}">
                            <input type="number" name="score" min="1" max="10" value="{{ a.score|default('') }}" style="width:70px;">
                            <input type="text" name="comment" value="{{ a.comment|default('') }}" style="flex:1;">
                            <button type="submit">Save</button>
                        </form>
                    </td>
                </tr>
                {% endfor %}
                </tbody>
            </table>
        </div>
    </div>

    <script>
        function addVocabItem() {
            const container = document.getElementById('vocabItems');
            const div = document.createElement('div');
            div.className = 'flex-row';
            div.innerHTML = '<input type="text" name="vocab_word[]" placeholder="Word"><input type="text" name="vocab_definition[]" placeholder="Definition"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            container.appendChild(div);
        }
        function addGrammarItem() {
            const container = document.getElementById('grammarItems');
            const div = document.createElement('div');
            div.className = 'flex-row';
            div.innerHTML = '<textarea name="grammar_prompt[]" rows="2" placeholder="Prompt"></textarea><input type="text" name="grammar_expected[]" placeholder="Expected answer"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            container.appendChild(div);
        }
        function addReadingQuestion() {
            const container = document.getElementById('readingQuestions');
            const div = document.createElement('div');
            div.className = 'question-item';
            div.innerHTML = `<input type="text" name="reading_q_text[]" placeholder="Question text" style="width:100%">
                            <input type="text" name="reading_q_expected[]" placeholder="Expected answer">
                            <button type="button" onclick="this.parentElement.remove()">Remove</button>`;
            container.appendChild(div);
        }
        function addListeningQuestion() {
            const container = document.getElementById('listeningQuestions');
            const div = document.createElement('div');
            div.className = 'question-item';
            div.innerHTML = `<input type="text" name="listening_q_text[]" placeholder="Question text" style="width:100%">
                            <input type="text" name="listening_q_options[]" placeholder="Options (comma separated)">
                            <input type="text" name="listening_q_answer[]" placeholder="Correct answer">
                            <button type="button" onclick="this.parentElement.remove()">Remove</button>`;
            container.appendChild(div);
        }
        function addSpeakingItem() {
            const container = document.getElementById('speakingItems');
            const div = document.createElement('div');
            div.className = 'flex-row';
            const typeSelect = document.querySelector('select[name="speaking_type"]');
            const isDescribe = typeSelect.value === 'describe_object';
            if (isDescribe) {
                div.innerHTML = '<input type="text" name="speaking_object[]" placeholder="Object name"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            } else {
                div.innerHTML = '<input type="text" name="speaking_question[]" placeholder="Question"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            }
            container.appendChild(div);
        }
        function addPronunciationItem() {
            const container = document.getElementById('pronunciationItems');
            const div = document.createElement('div');
            div.className = 'flex-row';
            const typeSelect = document.querySelector('select[name="pronunciation_type"]');
            const type = typeSelect.value;
            if (type === 'repeat_word') {
                div.innerHTML = '<input type="text" name="pron_word[]" placeholder="Word"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            } else if (type === 'minimal_pairs') {
                div.innerHTML = '<input type="text" name="pron_pair[]" placeholder="e.g. 'live/leave'"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            } else {
                div.innerHTML = '<input type="text" name="pron_word[]" placeholder="Word"><button type="button" onclick="this.parentElement.remove()">Remove</button>';
            }
            container.appendChild(div);
        }

        const listeningType = document.querySelector('select[name="listening_type"]');
        function toggleListeningFields() {
            const isFill = listeningType.value === 'listen_and_fill';
            document.getElementById('listenFillArea').style.display = isFill ? 'block' : 'none';
            document.getElementById('listenChoiceArea').style.display = isFill ? 'none' : 'block';
        }
        if (listeningType) {
            listeningType.addEventListener('change', toggleListeningFields);
            toggleListeningFields();
        }

        const speakingType = document.querySelector('select[name="speaking_type"]');
        if (speakingType) speakingType.addEventListener('change', () => {
            document.getElementById('speakingItems').innerHTML = '';
            addSpeakingItem();
        });

        const pronType = document.querySelector('select[name="pronunciation_type"]');
        if (pronType) pronType.addEventListener('change', () => {
            if (pronType.value === 'read_sentence') {
                document.getElementById('pronItemsArea').style.display = 'none';
                document.querySelector('textarea[name="pron_sentence"]').parentElement.style.display = 'block';
            } else {
                document.getElementById('pronItemsArea').style.display = 'block';
                document.querySelector('textarea[name="pron_sentence"]').parentElement.style.display = 'none';
                document.getElementById('pronunciationItems').innerHTML = '';
                addPronunciationItem();
            }
        });
    </script>
</body>
</html>
"""

# ------------------------------------------------------------
# Flask маршруты
# ------------------------------------------------------------
@app.route("/")
def student():
    return render_template_string(STUDENT_PAGE)

@app.route("/api/student-data")
def student_data():
    name = request.args.get('name', '')
    return jsonify({
        "periods": load_json(DEADLINES_FILE),
        "vocab": load_json(VOCAB_FILE),
        "grammar": load_json(GRAMMAR_FILE),
        "reading": load_json(READING_FILE),
        "listening": load_json(LISTENING_FILE),
        "speaking": load_json(SPEAKING_FILE),
        "pronunciation": load_json(PRONUNCIATION_FILE),
        "writing": load_json(WRITING_FILE),
        "feedback": [fb for fb in load_json(FEEDBACK_FILE) if fb.get('student') == name],
        "points": load_json(POINTS_FILE).get(name, 0),
        "badges": load_json(BADGES_FILE).get(name, []),
        "leaderboard": get_leaderboard(),
        "lastViewed": load_json(LAST_VIEWED_FILE).get(name, '')
    })

@app.route("/api/submit", methods=["POST"])
def api_submit():
    data = request.json
    name = data['student_name']
    seg = data['segment']
    payload = data['payload']
    answers = load_json(ANSWERS_FILE)
    entry = {"timestamp": datetime.now().isoformat(), "student_name": name, "segment": seg, "score": None, "comment": "", "answers": None, "audio_file": None}
    if seg == "vocabulary":
        entry["answers"] = payload.get("answers")
    elif seg == "grammar":
        entry["answers"] = payload.get("answers")
    elif seg == "reading":
        entry["answers"] = payload.get("answers")
    elif seg == "listening":
        entry["answers"] = payload.get("answers")
    elif seg == "speaking":
        entry["speaking_app"] = payload.get("app")
        entry["answers"] = payload.get("answer")
    elif seg == "pronunciation":
        entry["word"] = payload.get("word")
        entry["answers"] = payload.get("answer")
    elif seg == "writing":
        entry["text"] = payload.get("text")
    answers.append(entry)
    save_json(ANSWERS_FILE, answers)
    award_points(name, 10)
    check_badges(name)
    return jsonify({"status": "ok"})

@app.route("/api/submit-audio", methods=["POST"])
def submit_audio():
    if "audio" not in request.files:
        return "No audio", 400
    file = request.files["audio"]
    name = request.form["student_name"]
    seg = request.form["segment"]
    filename = secure_filename(f"{name}_{seg}_{datetime.now().timestamp()}.webm")
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
    answers = load_json(ANSWERS_FILE)
    entry = {"timestamp": datetime.now().isoformat(), "student_name": name, "segment": seg, "audio_file": filename, "score": None, "comment": ""}
    if seg == "speaking":
        entry["speaking_app"] = request.form.get("speaking_app")
    elif seg == "pronunciation":
        entry["word"] = request.form.get("pronunciation_word")
    answers.append(entry)
    save_json(ANSWERS_FILE, answers)
    award_points(name, 10)
    check_badges(name)
    return jsonify({"status": "ok"})

@app.route("/api/mark-feedback-read", methods=["POST"])
def mark_feedback_read():
    data = request.json
    name = data.get("name")
    if name:
        last = load_json(LAST_VIEWED_FILE)
        last[name] = datetime.now().isoformat()
        save_json(LAST_VIEWED_FILE, last)
    return jsonify({"status": "ok"})

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        else:
            return "Wrong password", 403
    if session.get("admin"):
        return redirect(url_for("admin_dashboard"))
    return '''
        <form method="post">
            <input type="password" name="password" placeholder="Password" required>
            <button type="submit">Login</button>
        </form>
    '''

@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin"): return redirect(url_for("admin"))
    return render_template_string(ADMIN_TEMPLATE,
        periods=load_json(DEADLINES_FILE),
        segments=["vocabulary","grammar","speaking","reading","listening","pronunciation","writing"],
        answers=load_json(ANSWERS_FILE),
        vocab=load_json(VOCAB_FILE),
        grammar=load_json(GRAMMAR_FILE),
        reading=load_json(READING_FILE),
        listening=load_json(LISTENING_FILE),
        speaking=load_json(SPEAKING_FILE),
        pronunciation=load_json(PRONUNCIATION_FILE),
        writing=load_json(WRITING_FILE)
    )

@app.route("/admin/set-periods", methods=["POST"])
def set_periods():
    if not session.get("admin"): return redirect(url_for("admin"))
    periods = {}
    for seg in ["vocabulary","grammar","speaking","reading","listening","pronunciation","writing"]:
        start = request.form.get(f"start_{seg}", "")
        end = request.form.get(f"end_{seg}", "")
        if start or end:
            periods[seg] = {"start": start, "end": end}
    save_json(DEADLINES_FILE, periods)
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-vocab", methods=["POST"])
def save_vocab():
    if not session.get("admin"): return redirect(url_for("admin"))
    vtype = request.form.get("vocab_type")
    words = request.form.getlist("vocab_word[]")
    defs = request.form.getlist("vocab_definition[]")
    data = [{"word": w, "definition": d} for w, d in zip(words, defs) if w and d]
    save_json(VOCAB_FILE, {"type": vtype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-grammar", methods=["POST"])
def save_grammar():
    if not session.get("admin"): return redirect(url_for("admin"))
    gtype = request.form.get("grammar_type")
    prompts = request.form.getlist("grammar_prompt[]")
    expected = request.form.getlist("grammar_expected[]")
    data = [{"prompt": p, "expected": e} for p, e in zip(prompts, expected) if p]
    save_json(GRAMMAR_FILE, {"type": gtype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-reading", methods=["POST"])
def save_reading():
    if not session.get("admin"): return redirect(url_for("admin"))
    rtype = request.form.get("reading_type")
    text = request.form.get("reading_text", "")
    q_texts = request.form.getlist("reading_q_text[]")
    q_expected = request.form.getlist("reading_q_expected[]")
    questions = []
    for qt, qe in zip(q_texts, q_expected):
        if qt.strip():
            questions.append({"text": qt.strip(), "expected": qe.strip()})
    save_json(READING_FILE, {"type": rtype, "data": {"text": text, "questions": questions}})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-listening", methods=["POST"])
def save_listening():
    if not session.get("admin"): return redirect(url_for("admin"))
    ltype = request.form.get("listening_type")
    youtube = request.form.get("youtube_url", "")
    audio = request.files.get("audio_file")
    audio_fn = load_json(LISTENING_FILE).get("data", {}).get("audio_file", "")
    if audio and audio.filename:
        fn = secure_filename(audio.filename)
        audio.save(os.path.join("data/listening", fn))
        audio_fn = fn
    fill_text = request.form.get("listening_fill_text", "")
    if ltype == "listen_and_fill":
        save_json(LISTENING_FILE, {"type": ltype, "data": {
            "youtube_url": youtube, "audio_file": audio_fn, "questions": [], "fill_text": fill_text
        }})
    else:
        q_texts = request.form.getlist("listening_q_text[]")
        q_options = request.form.getlist("listening_q_options[]")
        q_answers = request.form.getlist("listening_q_answer[]")
        questions = []
        for txt, opts, ans in zip(q_texts, q_options, q_answers):
            if txt.strip():
                options_list = [opt.strip() for opt in opts.split(",") if opt.strip()] if opts else []
                questions.append({
                    "question": txt.strip(),
                    "options": options_list,
                    "correct": ans.strip()
                })
        save_json(LISTENING_FILE, {"type": ltype, "data": {
            "youtube_url": youtube, "audio_file": audio_fn, "questions": questions, "fill_text": ""
        }})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-speaking", methods=["POST"])
def save_speaking():
    if not session.get("admin"): return redirect(url_for("admin"))
    stype = request.form.get("speaking_type")
    prompt = request.form.get("speaking_prompt", "")
    if stype == "describe_object":
        objects = request.form.getlist("speaking_object[]")
        data = {"prompt": prompt, "objects": objects}
    else:
        questions = request.form.getlist("speaking_question[]")
        data = {"prompt": prompt, "questions": questions}
    save_json(SPEAKING_FILE, {"type": stype, "data": data})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-pronunciation", methods=["POST"])
def save_pronunciation():
    if not session.get("admin"): return redirect(url_for("admin"))
    ptype = request.form.get("pronunciation_type")
    if ptype == "read_sentence":
        sentence = request.form.get("pron_sentence", "")
        save_json(PRONUNCIATION_FILE, {"type": ptype, "data": {"sentence": sentence}})
    elif ptype == "repeat_word":
        words = request.form.getlist("pron_word[]")
        save_json(PRONUNCIATION_FILE, {"type": ptype, "data": {"items": words}})
    elif ptype == "minimal_pairs":
        pairs = request.form.getlist("pron_pair[]")
        save_json(PRONUNCIATION_FILE, {"type": ptype, "data": {"items": pairs}})
    else:
        save_json(PRONUNCIATION_FILE, {"type": ptype, "data": {"items": []}})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/save-writing", methods=["POST"])
def save_writing():
    if not session.get("admin"): return redirect(url_for("admin"))
    wtype = request.form.get("writing_type")
    topic = request.form.get("writing_topic", "")
    instr = request.form.get("writing_instructions", "")
    save_json(WRITING_FILE, {"type": wtype, "data": {"topic": topic, "instructions": instr}})
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/add-feedback", methods=["POST"])
def add_feedback():
    if not session.get("admin"): return redirect(url_for("admin"))
    aid = int(request.form.get("answer_id"))
    score = request.form.get("score", "")
    comment = request.form.get("comment", "")
    answers = load_json(ANSWERS_FILE)
    if 0 <= aid < len(answers):
        answers[aid]["score"] = int(score) if score else None
        answers[aid]["comment"] = comment
        save_json(ANSWERS_FILE, answers)
        fb = load_json(FEEDBACK_FILE)
        fb.append({
            "timestamp": datetime.now().isoformat(),
            "student": answers[aid]["student_name"],
            "segment": answers[aid]["segment"],
            "comment": comment,
            "score": int(score) if score else None
        })
        save_json(FEEDBACK_FILE, fb)
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect(url_for("admin"))

@app.route("/uploads/listening/<filename>")
def listening_file(filename):
    return send_from_directory("data/listening", filename)

@app.route("/uploads/<filename>")
def uploaded_file(filename):
    if not session.get("admin"):
        return "Unauthorized", 401
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)