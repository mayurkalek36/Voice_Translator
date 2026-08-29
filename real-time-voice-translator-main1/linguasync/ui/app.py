import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from linguasync.config import get_data_dir, load_settings, save_settings
from linguasync.audio.enrollment import record_voice_sample
from linguasync.constants import LANGUAGE_CODES, LANGUAGE_NAMES, MODE_HYBRID, MODE_OFFLINE, MODE_ONLINE
from linguasync.tts.voice_clone import get_voice_sample_path
from linguasync.emotion.detector import EmotionDetector
from linguasync.features.camera_translator import CameraTranslator
from linguasync.features.meeting_translator import MeetingTranslator
from linguasync.features.translated_audio_timeline import TranslatedAudioTimeline
from linguasync.features.video_translator import VideoDubbingService
from linguasync.lang_utils import resolve_lang
from linguasync.pipeline import TranslationPipeline
from linguasync.ui.theme import COLORS, apply_theme, make_button, make_card, make_entry, make_text


class LinguaSyncApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.geometry("1000x760")
        self.root.title("GJMR² Translate — Speak • Translate • Connect")
        self.root.minsize(920, 680)

        self.settings = load_settings()
        self.event_queue: queue.Queue = queue.Queue()
        self.pipeline = TranslationPipeline(event_queue=self.event_queue)
        self.meeting = MeetingTranslator()
        self.meeting.register_speaker("Speaker 1")
        self.camera = CameraTranslator()
        self.emotion = EmotionDetector()
        self._camera_preview_running = False
        self._camera_photo = None
        self._camera_recording = False
        self._video_timeline: TranslatedAudioTimeline | None = None
        self._video_dubber = VideoDubbingService(self.pipeline)
        self._meeting_browser_widget = None

        self._load_icon()
        apply_theme(self.root)
        self._build_ui()
        self._poll_events()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(500, self._startup_check)

    def _load_icon(self) -> None:
        self.header_logo = None
        root_dir = Path(__file__).resolve().parents[2]
        logo_candidates = [
            root_dir / "assets" / "logo.png",
            Path("assets/logo.png"),
            root_dir / "assets" / "logo_wordmark.png",
        ]
        for logo_path in logo_candidates:
            if not logo_path.exists():
                continue
            try:
                from PIL import Image, ImageTk

                icon_img = Image.open(logo_path)
                try:
                    resample = Image.Resampling.LANCZOS
                except AttributeError:
                    resample = Image.LANCZOS
                header_img = icon_img.copy()
                header_img.thumbnail((220, 58), resample)
                self.header_logo = ImageTk.PhotoImage(header_img)
                small = icon_img.copy()
                small.thumbnail((32, 32), resample)
                self.app_icon = ImageTk.PhotoImage(small)
                self.root.iconphoto(True, self.app_icon)
                break
            except Exception:
                self.header_logo = None

    def _build_ui(self) -> None:
        header = tk.Frame(
            self.root,
            bg=COLORS["header"],
            height=68,
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        brand = tk.Frame(header, bg=COLORS["header"])
        brand.pack(side=tk.LEFT, padx=18, pady=8)
        if getattr(self, "header_logo", None):
            tk.Label(brand, image=self.header_logo, bg=COLORS["header"]).pack(side=tk.LEFT, padx=(0, 10))
        title_col = tk.Frame(brand, bg=COLORS["header"])
        title_col.pack(side=tk.LEFT)
        tk.Label(
            title_col,
            text="GJMR² Translate",
            font=("Segoe UI", 18, "bold"),
            fg=COLORS["accent"],
            bg=COLORS["header"],
        ).pack(anchor=tk.W)
        tk.Label(
            title_col,
            text="Speak • Translate • Connect",
            font=("Segoe UI", 9),
            fg=COLORS["accent_teal"],
            bg=COLORS["header"],
        ).pack(anchor=tk.W)
        self.status_var = tk.StringVar(value="Ready")
        status_frame = tk.Frame(header, bg=COLORS["surface2"], padx=12, pady=6)
        status_frame.pack(side=tk.RIGHT, padx=22, pady=16)
        tk.Label(
            status_frame,
            textvariable=self.status_var,
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["success"],
            bg=COLORS["surface2"],
        ).pack()

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=14, pady=12)

        self._build_voice_tab()
        self._build_meeting_tab()
        self._build_camera_tab()
        self._build_video_studio_tab()
        self._build_memory_tab()
        self._build_settings_tab()

        footer = tk.Frame(self.root, bg=COLORS["bg"])
        footer.pack(fill=tk.X, padx=14, pady=(0, 12))
        make_button(footer, text="About", command=self._show_about, color="neutral").pack(
            side=tk.RIGHT
        )

    def _build_voice_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.voice_tab = tab
        self.notebook.add(tab, text="🎙️ Voice")

        tk.Label(
            tab,
            text="Microphone only — speak and get instant translation here. "
            "Import a text file or export your translations below.",
            justify=tk.LEFT,
            wraplength=820,
            fg=COLORS["muted"],
            bg=COLORS["bg"],
        ).pack(anchor=tk.W, pady=(6, 0))

        controls = tk.Frame(tab, bg=COLORS["bg"])
        controls.pack(fill=tk.X, pady=10)

        tk.Label(controls, text="Input:", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=0, column=0, padx=4
        )
        self.input_lang = ttk.Combobox(controls, values=["auto"] + LANGUAGE_NAMES, width=18)
        self.input_lang.set("auto")
        self.input_lang.grid(row=0, column=1, padx=4)

        tk.Label(controls, text="Output:", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=0, column=2, padx=4
        )
        self.output_lang = ttk.Combobox(controls, values=LANGUAGE_NAMES, width=18)
        self.output_lang.set("English")
        self.output_lang.grid(row=0, column=3, padx=4)

        self.mode_label = tk.Label(
            controls,
            text=f"Mode: {self.settings.get('mode', 'online').upper()}",
            bg=COLORS["bg"],
            fg=COLORS["info"],
            font=("Segoe UI", 9, "bold"),
        )
        self.mode_label.grid(row=0, column=4, padx=12)

        make_button(controls, text="▶ Start", command=self._start_voice, color="success").grid(
            row=0, column=5, padx=4
        )
        make_button(controls, text="■ Stop", command=self._stop_voice, color="danger").grid(
            row=0, column=6, padx=4
        )
        make_button(controls, text="Test Mic", command=self._test_mic, color="info").grid(
            row=0, column=7, padx=4
        )

        file_row = tk.Frame(tab, bg=COLORS["bg"])
        file_row.pack(fill=tk.X, pady=6)
        make_button(file_row, text="📂 Import Text File", command=self._import_text_file).pack(
            side=tk.LEFT, padx=4
        )
        make_button(file_row, text="💾 Export Translation", command=self._export_translation).pack(
            side=tk.LEFT, padx=4
        )
        make_button(file_row, text="📄 Export SRT", command=self._export_subtitles).pack(
            side=tk.LEFT, padx=4
        )
        make_button(file_row, text="Clear Text", command=self._clear_voice_text, color="neutral").pack(
            side=tk.LEFT, padx=4
        )

        text_row = tk.Frame(tab, bg=COLORS["bg"])
        text_row.pack(fill=tk.X, pady=4)
        self.manual_input = make_entry(text_row, width=50)
        self.manual_input.pack(side=tk.LEFT, padx=4)
        self.manual_input.bind("<Return>", lambda e: self._translate_manual())
        make_button(text_row, text="Translate Text", command=self._translate_manual).pack(
            side=tk.LEFT, padx=4
        )

        panes = tk.PanedWindow(
            tab, orient=tk.HORIZONTAL, bg=COLORS["bg"], sashwidth=6, sashrelief=tk.FLAT
        )
        panes.pack(fill=tk.BOTH, expand=True, pady=8)

        left = tk.Frame(panes, bg=COLORS["bg"])
        right = tk.Frame(panes, bg=COLORS["bg"])
        panes.add(left, width=400)
        panes.add(right, width=400)

        tk.Label(
            left, text="Recognized Text", bg=COLORS["bg"], fg=COLORS["accent"], font=("Segoe UI", 10, "bold")
        ).pack(anchor=tk.W)
        self.input_text = make_text(left, height=16)
        self.input_text.pack(fill=tk.BOTH, expand=True, pady=4)

        tk.Label(
            right, text="Translated Text", bg=COLORS["bg"], fg=COLORS["success"], font=("Segoe UI", 10, "bold")
        ).pack(anchor=tk.W)
        self.output_text = make_text(right, height=16)
        self.output_text.pack(fill=tk.BOTH, expand=True, pady=4)

        self.emotion_var = tk.StringVar(value="Emotion: —")
        tk.Label(
            tab,
            textvariable=self.emotion_var,
            font=("Segoe UI", 10, "italic"),
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor=tk.W, pady=4)

    def _build_meeting_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.meeting_tab = tab
        self.notebook.add(tab, text="👥 Meeting")

        top = make_card(tab)
        top.pack(fill=tk.X, pady=(8, 6), padx=2)
        inner = tk.Frame(top, bg=COLORS["surface"])
        inner.pack(fill=tk.X, padx=12, pady=10)
        tk.Label(
            inner,
            text="Advanced multi-speaker meeting — per-speaker translation, export, and live stats.",
            wraplength=820,
            justify=tk.LEFT,
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        ).pack(anchor=tk.W, pady=(0, 8))

        title_row = tk.Frame(inner, bg=COLORS["surface"])
        title_row.pack(fill=tk.X, pady=4)
        tk.Label(title_row, text="Meeting title:", bg=COLORS["surface"], fg=COLORS["text"]).pack(
            side=tk.LEFT
        )
        self.meeting_title_var = tk.StringVar(value="Team Meeting")
        tk.Entry(
            title_row,
            textvariable=self.meeting_title_var,
            width=40,
            bg=COLORS["surface2"],
            fg=COLORS["text"],
            relief=tk.FLAT,
            font=("Segoe UI", 10),
        ).pack(side=tk.LEFT, padx=8)

        lang_row = tk.Frame(inner, bg=COLORS["surface"])
        lang_row.pack(fill=tk.X, pady=4)
        tk.Label(lang_row, text="Input:", bg=COLORS["surface"], fg=COLORS["text"]).pack(side=tk.LEFT)
        self.meeting_input_lang = ttk.Combobox(lang_row, values=["auto"] + LANGUAGE_NAMES, width=16)
        self.meeting_input_lang.set(self.input_lang.get() if hasattr(self, "input_lang") else "auto")
        self.meeting_input_lang.pack(side=tk.LEFT, padx=6)
        tk.Label(lang_row, text="Output:", bg=COLORS["surface"], fg=COLORS["text"]).pack(side=tk.LEFT, padx=(8, 0))
        self.meeting_output_lang = ttk.Combobox(lang_row, values=LANGUAGE_NAMES, width=16)
        self.meeting_output_lang.set(self.output_lang.get() if hasattr(self, "output_lang") else "English")
        self.meeting_output_lang.pack(side=tk.LEFT, padx=6)

        opt_row = tk.Frame(inner, bg=COLORS["surface"])
        opt_row.pack(fill=tk.X, pady=6)
        self.meeting_auto_speak_var = tk.BooleanVar(
            value=self.settings.get("meeting_auto_speak", True)
        )
        self.meeting_timestamps_var = tk.BooleanVar(
            value=self.settings.get("meeting_show_timestamps", True)
        )
        tk.Checkbutton(
            opt_row,
            text="Speak translations aloud",
            variable=self.meeting_auto_speak_var,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            activebackground=COLORS["surface"],
            selectcolor=COLORS["surface2"],
        ).pack(side=tk.LEFT, padx=(0, 16))
        tk.Checkbutton(
            opt_row,
            text="Show timestamps",
            variable=self.meeting_timestamps_var,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            activebackground=COLORS["surface"],
            selectcolor=COLORS["surface2"],
        ).pack(side=tk.LEFT)
        self.meeting_realtime_var = tk.BooleanVar(
            value=self.settings.get("meeting_realtime", True)
        )
        tk.Checkbutton(
            opt_row,
            text="Real-time (no wait)",
            variable=self.meeting_realtime_var,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            activebackground=COLORS["surface"],
            selectcolor=COLORS["surface2"],
        ).pack(side=tk.LEFT, padx=(16, 0))

        source_row = tk.Frame(inner, bg=COLORS["surface"])
        source_row.pack(fill=tk.X, pady=4)
        tk.Label(source_row, text="Meeting room:", bg=COLORS["surface"], fg=COLORS["text"]).pack(
            side=tk.LEFT
        )
        self._meeting_source_map = {
            "In-App Live": "in_app",
            "Google Meet": "google_meet",
            "Microsoft Teams": "microsoft_teams",
            "Zoom": "zoom",
        }
        self._meeting_source_rev = {v: k for k, v in self._meeting_source_map.items()}
        saved_source = self.settings.get("meeting_source", "in_app")
        self.meeting_source_var = tk.StringVar(
            value=self._meeting_source_rev.get(saved_source, "In-App Live")
        )
        self.meeting_source_combo = ttk.Combobox(
            source_row,
            textvariable=self.meeting_source_var,
            values=list(self._meeting_source_map.keys()),
            width=22,
            state="readonly",
        )
        self.meeting_source_combo.pack(side=tk.LEFT, padx=8)
        self.meeting_source_combo.bind("<<ComboboxSelected>>", self._on_meeting_source_change)
        make_button(
            source_row, text="Open Meeting Page", command=self._open_meeting_browser, color="info"
        ).pack(side=tk.LEFT, padx=4)
        tk.Label(
            source_row,
            text="Stays inside this app — translation runs live on your mic.",
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=("Segoe UI", 8),
        ).pack(side=tk.LEFT, padx=8)

        row = tk.Frame(inner, bg=COLORS["surface"])
        row.pack(fill=tk.X, pady=6)
        tk.Label(row, text="Active speaker:", bg=COLORS["surface"], fg=COLORS["text"]).pack(side=tk.LEFT)
        self.speaker_var = tk.StringVar(value="Speaker 1")
        self.speaker_combo = ttk.Combobox(
            row, textvariable=self.speaker_var, values=["Speaker 1"], width=18
        )
        self.speaker_combo.pack(side=tk.LEFT, padx=6)
        make_button(row, text="+ Add", command=self._add_speaker, color="neutral").pack(side=tk.LEFT, padx=3)
        make_button(row, text="Rename", command=self._rename_speaker, color="neutral").pack(side=tk.LEFT, padx=3)
        make_button(row, text="Remove", command=self._remove_speaker, color="neutral").pack(side=tk.LEFT, padx=3)
        make_button(row, text="▶ Start Meeting", command=self._start_meeting, color="success").pack(
            side=tk.LEFT, padx=6
        )
        make_button(row, text="■ Stop", command=self._stop_voice, color="danger").pack(side=tk.LEFT, padx=3)
        make_button(row, text="Clear", command=self._clear_meeting, color="neutral").pack(side=tk.LEFT, padx=3)
        make_button(row, text="Export", command=self._export_meeting, color="info").pack(side=tk.LEFT, padx=3)

        self.meeting_stats_var = tk.StringVar(value="Turns: 0 | Speakers: 1 | Duration: 00:00")
        tk.Label(
            inner,
            textvariable=self.meeting_stats_var,
            bg=COLORS["surface"],
            fg=COLORS["accent_purple"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor=tk.W, pady=(4, 0))

        panes = tk.PanedWindow(tab, orient=tk.HORIZONTAL, bg=COLORS["bg"], sashwidth=4)
        panes.pack(fill=tk.BOTH, expand=True, pady=8)

        left = tk.Frame(panes, bg=COLORS["bg"])
        right = tk.Frame(panes, bg=COLORS["bg"])
        panes.add(left, width=320)
        panes.add(right, width=320)
        tk.Label(
            left, text="Original Speech", bg=COLORS["bg"], fg=COLORS["accent"], font=("Segoe UI", 10, "bold")
        ).pack(anchor=tk.W)
        self.meeting_source_text = make_text(left, height=14)
        self.meeting_source_text.pack(fill=tk.BOTH, expand=True, pady=4)

        tk.Label(
            right, text="Translated Speech", bg=COLORS["bg"], fg=COLORS["success"], font=("Segoe UI", 10, "bold")
        ).pack(anchor=tk.W)
        self.meeting_translated_text = make_text(right, height=14)
        self.meeting_translated_text.pack(fill=tk.BOTH, expand=True, pady=4)

        tk.Label(
            tab, text="Full Meeting Transcript", bg=COLORS["bg"], fg=COLORS["text"], font=("Segoe UI", 10, "bold")
        ).pack(anchor=tk.W)
        self.meeting_text = make_text(tab, height=6)
        self.meeting_text.pack(fill=tk.BOTH, expand=True, pady=(4, 4))

        browser_card = make_card(tab)
        browser_card.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        tk.Label(
            browser_card,
            text="In-App Browser Meeting (Google Meet / Teams / Zoom)",
            bg=COLORS["surface"],
            fg=COLORS["accent"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor=tk.W, padx=12, pady=(8, 4))
        self.meeting_browser_host = tk.Frame(browser_card, bg=COLORS["surface2"], height=220)
        self.meeting_browser_host.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        self.meeting_browser_host.pack_propagate(False)
        self._show_meeting_browser_placeholder()

    def _build_camera_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.camera_tab = tab
        self.notebook.add(tab, text="📷 Camera")

        tk.Label(
            tab,
            text="Open camera, speak to translate in real time, record video, or scan printed text.",
            justify=tk.LEFT,
            wraplength=820,
            bg=COLORS["bg"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
        ).pack(anchor=tk.W, pady=(8, 4))

        preview_card = make_card(tab)
        preview_card.pack(fill=tk.BOTH, expand=True, pady=8)

        cam_row = tk.Frame(preview_card, bg=COLORS["surface"])
        cam_row.pack(fill=tk.X, padx=12, pady=10)
        make_button(cam_row, text="Open Camera", command=self._open_camera_preview, color="info").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="Close Camera", command=self._close_camera_preview, color="neutral").pack(
            side=tk.LEFT, padx=4
        )
        self.camera_translated_video_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            cam_row,
            text="Translated voice in video",
            variable=self.camera_translated_video_var,
            bg=COLORS["surface"],
            fg=COLORS["text"],
            activebackground=COLORS["surface"],
            selectcolor=COLORS["surface2"],
        ).pack(side=tk.LEFT, padx=(8, 4))
        make_button(cam_row, text="● Record Video", command=self._start_video_recording, color="danger").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="■ Stop & Save Video", command=self._stop_video_recording, color="success").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="Scan Text (OCR)", command=self._camera_capture, color="accent").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="▶ Voice Translate", command=self._start_camera_voice, color="success").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="■ Stop Voice", command=self._stop_voice, color="danger").pack(
            side=tk.LEFT, padx=4
        )
        make_button(cam_row, text="Clear Text", command=self._clear_camera_voice_text, color="neutral").pack(
            side=tk.LEFT, padx=4
        )

        self.camera_record_var = tk.StringVar(value="Video: not recording")
        tk.Label(
            cam_row,
            textvariable=self.camera_record_var,
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
        ).pack(side=tk.RIGHT, padx=8)

        self.camera_canvas = tk.Canvas(
            preview_card,
            bg="#1e293b",
            height=380,
            highlightthickness=0,
        )
        self.camera_canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))
        self.camera_canvas.create_text(
            420,
            190,
            text="Click “Open Camera” to see yourself here",
            fill="#94a3b8",
            font=("Segoe UI", 12),
            tags="placeholder",
        )

        voice_card = make_card(tab)
        voice_card.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        tk.Label(
            voice_card,
            text="Voice — Recognized & Translated (speak while camera is on)",
            bg=COLORS["surface"],
            fg=COLORS["accent"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor=tk.W, padx=12, pady=(10, 4))

        cam_panes = tk.PanedWindow(
            voice_card, orient=tk.HORIZONTAL, bg=COLORS["surface"], sashwidth=4
        )
        cam_panes.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 8))
        cam_left = tk.Frame(cam_panes, bg=COLORS["surface"])
        cam_right = tk.Frame(cam_panes, bg=COLORS["surface"])
        cam_panes.add(cam_left, width=380)
        cam_panes.add(cam_right, width=380)
        tk.Label(
            cam_left, text="Recognized Text", bg=COLORS["surface"], fg=COLORS["text"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W)
        self.camera_recognized_text = make_text(cam_left, height=6)
        self.camera_recognized_text.pack(fill=tk.BOTH, expand=True, pady=4)
        tk.Label(
            cam_right, text="Translated Text", bg=COLORS["surface"], fg=COLORS["success"], font=("Segoe UI", 9, "bold")
        ).pack(anchor=tk.W)
        self.camera_translated_text = make_text(cam_right, height=6)
        self.camera_translated_text.pack(fill=tk.BOTH, expand=True, pady=4)

        ocr_card = make_card(tab)
        ocr_card.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        tk.Label(
            ocr_card,
            text="OCR — Scanned Text & Translation",
            bg=COLORS["surface"],
            fg=COLORS["accent"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor=tk.W, padx=12, pady=(10, 4))
        self.camera_text = make_text(ocr_card, height=5)
        self.camera_text.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

    def _build_video_studio_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.video_studio_tab = tab
        self.notebook.add(tab, text="🎬 Video Studio")

        card = make_card(tab)
        card.pack(fill=tk.BOTH, expand=True, pady=8)

        inner = tk.Frame(card, bg=COLORS["surface"])
        inner.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)
        tk.Label(
            inner,
            text="Professional video dubbing — upload or record, translate voice, download MP4.",
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            wraplength=820,
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(0, 10))

        lang_row = tk.Frame(inner, bg=COLORS["surface"])
        lang_row.pack(fill=tk.X, pady=4)
        tk.Label(lang_row, text="From:", bg=COLORS["surface"], fg=COLORS["text"]).pack(side=tk.LEFT)
        self.studio_input_lang = ttk.Combobox(lang_row, values=["auto"] + LANGUAGE_NAMES, width=16)
        self.studio_input_lang.set("auto")
        self.studio_input_lang.pack(side=tk.LEFT, padx=6)
        tk.Label(lang_row, text="To:", bg=COLORS["surface"], fg=COLORS["text"]).pack(side=tk.LEFT, padx=(8, 0))
        self.studio_output_lang = ttk.Combobox(lang_row, values=LANGUAGE_NAMES, width=16)
        self.studio_output_lang.set("Hindi")
        self.studio_output_lang.pack(side=tk.LEFT, padx=6)

        btn_row = tk.Frame(inner, bg=COLORS["surface"])
        btn_row.pack(fill=tk.X, pady=10)
        make_button(btn_row, text="📂 Choose Video File", command=self._studio_pick_video, color="info").pack(
            side=tk.LEFT, padx=4
        )
        make_button(btn_row, text="▶ Translate & Dub", command=self._studio_dub_video, color="success").pack(
            side=tk.LEFT, padx=4
        )

        self.studio_file_var = tk.StringVar(value="No video selected")
        tk.Label(
            inner, textvariable=self.studio_file_var, bg=COLORS["surface"], fg=COLORS["text"]
        ).pack(anchor=tk.W, pady=4)
        self.studio_progress_var = tk.StringVar(value="Ready")
        tk.Label(
            inner,
            textvariable=self.studio_progress_var,
            bg=COLORS["surface"],
            fg=COLORS["accent_teal"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor=tk.W, pady=4)

        self.studio_log = make_text(inner, height=14)
        self.studio_log.pack(fill=tk.BOTH, expand=True, pady=8)
        self._studio_video_path: Path | None = None

    def _build_memory_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="🔄 Memory")

        tk.Label(
            tab,
            text="Translation Memory — frequently used phrases are cached for faster, consistent translation.",
            bg=COLORS["bg"],
            fg=COLORS["muted"],
        ).pack(anchor=tk.W, pady=8)

        btn_row = tk.Frame(tab, bg=COLORS["bg"])
        btn_row.pack(fill=tk.X)
        make_button(btn_row, text="Refresh", command=self._refresh_memory, color="info").pack(
            side=tk.LEFT, padx=4
        )
        make_button(btn_row, text="Clear Memory", command=self._clear_memory, color="danger").pack(
            side=tk.LEFT, padx=4
        )

        self.memory_text = make_text(tab, height=22)
        self.memory_text.pack(fill=tk.BOTH, expand=True, pady=8)
        self._refresh_memory()

    def _build_settings_tab(self) -> None:
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="⚙️ Settings")

        frame = tk.Frame(tab, bg=COLORS["bg"])
        frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.setting_vars = {}
        options = [
            ("mode", "Processing mode", [MODE_ONLINE, MODE_OFFLINE, MODE_HYBRID]),
            ("noise_cancellation", "Noise cancellation", [True, False]),
            ("context_understanding", "AI context understanding", [True, False]),
            ("emotion_detection", "Emotion detection", [True, False]),
            ("translation_memory", "Translation memory", [True, False]),
            ("accent_adaptation", "Accent / dialect adaptation", [True, False]),
            ("voice_clone_enabled", "Voice clone (beta)", [True, False]),
        ]

        for i, (key, label, values) in enumerate(options):
            tk.Label(frame, text=label, bg=COLORS["bg"], fg=COLORS["text"]).grid(
                row=i, column=0, sticky=tk.W, pady=4
            )
            var = tk.StringVar(value=str(self.settings.get(key, values[0])))
            self.setting_vars[key] = var
            if isinstance(values[0], bool):
                cb = ttk.Combobox(frame, textvariable=var, values=["True", "False"], width=20)
            else:
                cb = ttk.Combobox(frame, textvariable=var, values=[str(v) for v in values], width=20)
            cb.grid(row=i, column=1, sticky=tk.W, padx=8, pady=4)

        tk.Label(frame, text="Voice profile", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=len(options), column=0, sticky=tk.W, pady=4
        )
        self.voice_profile_var = tk.StringVar(value=self.settings.get("voice_profile", "default"))
        ttk.Combobox(
            frame,
            textvariable=self.voice_profile_var,
            values=["default", "calm", "energetic", "deep"],
            width=20,
        ).grid(row=len(options), column=1, sticky=tk.W, padx=8, pady=4)

        tk.Label(frame, text="Whisper model (offline)", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=len(options) + 1, column=0, sticky=tk.W, pady=4
        )
        self.whisper_var = tk.StringVar(value=self.settings.get("offline_whisper_model", "base"))
        ttk.Combobox(
            frame,
            textvariable=self.whisper_var,
            values=["tiny", "base", "small", "medium"],
            width=20,
        ).grid(row=len(options) + 1, column=1, sticky=tk.W, padx=8, pady=4)

        tk.Label(frame, text="Context window (turns)", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=len(options) + 2, column=0, sticky=tk.W, pady=4
        )
        self.context_window_var = tk.StringVar(
            value=str(self.settings.get("context_window", 5))
        )
        ttk.Combobox(
            frame,
            textvariable=self.context_window_var,
            values=["3", "5", "8", "10", "15"],
            width=20,
        ).grid(row=len(options) + 2, column=1, sticky=tk.W, padx=8, pady=4)

        tk.Label(frame, text="Speak on text import", bg=COLORS["bg"], fg=COLORS["text"]).grid(
            row=len(options) + 3, column=0, sticky=tk.W, pady=4
        )
        self.import_speak_var = tk.StringVar(
            value=str(self.settings.get("import_speak_lines", True))
        )
        ttk.Combobox(
            frame,
            textvariable=self.import_speak_var,
            values=["True", "False"],
            width=20,
        ).grid(row=len(options) + 3, column=1, sticky=tk.W, padx=8, pady=4)

        voice_row = len(options) + 4
        tk.Label(
            frame,
            text="Voice cloning",
            font=("Segoe UI", 10, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"],
        ).grid(row=voice_row, column=0, columnspan=2, sticky=tk.W, pady=(12, 4))
        vbtn = tk.Frame(frame, bg=COLORS["bg"])
        vbtn.grid(row=voice_row + 1, column=0, columnspan=2, sticky=tk.W)
        make_button(vbtn, text="🎙️ Record voice sample (8s)", command=self._record_voice).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        make_button(vbtn, text="📁 Upload sample", command=self._upload_voice, color="neutral").pack(
            side=tk.LEFT, padx=4
        )
        self.voice_status_var = tk.StringVar(value=self._voice_status_text())
        tk.Label(
            frame,
            textvariable=self.voice_status_var,
            fg=COLORS["muted"],
            bg=COLORS["bg"],
        ).grid(row=voice_row + 2, column=0, columnspan=2, sticky=tk.W, pady=4)

        make_button(frame, text="Save Settings", command=self._save_settings, color="success").grid(
            row=voice_row + 3, column=0, columnspan=2, pady=16, sticky=tk.W
        )

        roadmap = """
v3.1 — Hybrid mode (offline first, online fallback) · Web server: python run_server.py
Voice clone: record 8s sample + enable Voice clone + pip install TTS (optional GPU)
        """
        tk.Label(frame, text=roadmap, justify=tk.LEFT, fg=COLORS["muted"], bg=COLORS["bg"]).grid(
            row=voice_row + 4, column=0, columnspan=2, sticky=tk.W
        )

    def _meeting_source_key(self) -> str:
        label = self.meeting_source_var.get()
        return self._meeting_source_map.get(label, "in_app")

    def _meeting_browser_url(self) -> str:
        source = self._meeting_source_key()
        urls = {
            "google_meet": "https://meet.google.com/",
            "microsoft_teams": "https://teams.microsoft.com/",
            "zoom": "https://zoom.us/join",
            "in_app": "about:blank",
        }
        return urls.get(source, "about:blank")

    def _show_meeting_browser_placeholder(self) -> None:
        for child in self.meeting_browser_host.winfo_children():
            child.destroy()
        tk.Label(
            self.meeting_browser_host,
            text="Select Google Meet / Teams / Zoom above,\nthen click “Open Meeting Page”.",
            bg=COLORS["surface2"],
            fg=COLORS["muted"],
            font=("Segoe UI", 10),
            justify=tk.CENTER,
        ).pack(expand=True)

    def _open_meeting_browser(self) -> None:
        url = self._meeting_browser_url()
        if url == "about:blank":
            self._show_meeting_browser_placeholder()
            return
        for child in self.meeting_browser_host.winfo_children():
            child.destroy()
        try:
            from tkinterweb import HtmlFrame

            frame = HtmlFrame(self.meeting_browser_host, messages_enabled=False)
            frame.load_website(url)
            frame.pack(fill=tk.BOTH, expand=True)
            self._meeting_browser_widget = frame
            self.status_var.set("Meeting page loaded in app")
        except ImportError:
            tk.Label(
                self.meeting_browser_host,
                text=f"Install in-app browser:\n  pip install tkinterweb\n\nOpening externally:\n{url}",
                bg=COLORS["surface2"],
                fg=COLORS["muted"],
                justify=tk.CENTER,
            ).pack(expand=True)
            import webbrowser

            webbrowser.open(url)

    def _on_meeting_source_change(self, _event=None) -> None:
        self.settings["meeting_source"] = self._meeting_source_key()
        save_settings(self.settings)
        if self._meeting_source_key() != "in_app":
            self._open_meeting_browser()
        else:
            self._show_meeting_browser_placeholder()

    def _studio_pick_video(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[
                ("Video files", "*.mp4 *.avi *.mov *.mkv"),
                ("All files", "*.*"),
            ]
        )
        if not path:
            return
        self._studio_video_path = Path(path)
        self.studio_file_var.set(self._studio_video_path.name)
        self.studio_log.insert(tk.END, f"Selected: {path}\n")

    def _studio_dub_video(self) -> None:
        if not self._studio_video_path or not self._studio_video_path.exists():
            messagebox.showwarning("Video Studio", "Choose a video file first.")
            return
        out = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[("MP4 video", "*.mp4"), ("All files", "*.*")],
            title="Save translated video as",
        )
        if not out:
            return
        inp = self._lang_code(self.studio_input_lang.get())
        tgt = self._lang_code(self.studio_output_lang.get())
        if inp == tgt:
            messagebox.showwarning("Languages", "Source and target languages must differ.")
            return

        def worker():
            def progress(msg):
                self.root.after(0, lambda m=msg: self.studio_progress_var.set(m))
                self.root.after(0, lambda m=msg: self.studio_log.insert(tk.END, f"{m}\n"))

            try:
                self.pipeline.reload_settings()
                result = self._video_dubber.dub_video(
                    self._studio_video_path,
                    Path(out),
                    inp,
                    tgt,
                    on_progress=progress,
                )
                self.root.after(
                    0,
                    lambda: messagebox.showinfo(
                        "Video Studio",
                        f"Translated video saved to:\n{result}",
                    ),
                )
            except Exception as exc:
                self.root.after(0, lambda: messagebox.showerror("Video Studio", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _lang_code(self, name_or_code: str) -> str:
        return resolve_lang(name_or_code)

    def _startup_check(self) -> None:
        issues = []
        try:
            import pyaudio  # noqa: F401
        except ImportError:
            issues.append("PyAudio missing — run: pip install pyaudio")

        try:
            import imageio_ffmpeg  # noqa: F401
        except ImportError:
            issues.append(
                "Video audio merge: run pip install imageio-ffmpeg\n"
                "(needed to save camera video WITH sound)"
            )

        mode = self.settings.get("mode", MODE_ONLINE)
        if mode == MODE_OFFLINE:
            from linguasync.stt.whisper_provider import WhisperSTT
            from linguasync.translation.argos_provider import ArgosTranslateProvider
            if not WhisperSTT().is_available or not ArgosTranslateProvider().is_available:
                issues.append(
                    "Offline mode selected but packages missing.\n"
                    "Run: pip install -r requirements-offline.txt\n"
                    "Or set Settings → mode → online"
                )
                self.settings["mode"] = MODE_ONLINE
                save_settings(self.settings)
                mode = MODE_ONLINE

        self.mode_label.config(text=f"Mode: {mode.upper()}")

        if issues:
            messagebox.showwarning("Setup needed", "\n\n".join(issues))

    def _test_mic(self) -> None:
        self.status_var.set("Testing microphone…")
        self.root.update_idletasks()
        try:
            self.pipeline.audio._calibrated = False
            self.pipeline.audio.calibrate()
            self.pipeline.audio.listen(timeout=5.0, phrase_time_limit=5.0)
            messagebox.showinfo("Mic Test", "Microphone is working! Audio was detected.")
            self.status_var.set("Mic OK")
        except Exception as exc:
            messagebox.showerror("Mic Test Failed", str(exc))
            self.status_var.set("Mic error")

    def _translate_manual(self) -> None:
        text = self.manual_input.get().strip()
        if not text:
            return
        inp = self._lang_code(self.input_lang.get())
        out = self._lang_code(self.output_lang.get())
        try:
            self.pipeline.reload_settings()
            result = self.pipeline.translate_text(text, inp, out, speak=True)
            self.input_text.insert(tk.END, f"{result.source_text}\n")
            emoji = self.emotion.label_emoji(result.emotion)
            mem = " (cached)" if result.from_memory else ""
            self.output_text.insert(tk.END, f"{result.translated_text} {emoji}{mem}\n")
            self.emotion_var.set(f"Emotion: {result.emotion} {emoji} | Mode: {result.mode}")
            self.status_var.set("Translation complete")
            self.manual_input.delete(0, tk.END)
            self._refresh_memory()
        except Exception as exc:
            messagebox.showerror("Translation Error", str(exc))
            self.status_var.set("Error")

    def _start_voice(self) -> None:
        inp = self._lang_code(self.input_lang.get())
        out = self._lang_code(self.output_lang.get())
        if inp == out:
            messagebox.showwarning("Languages", "Input and output languages must be different.")
            return
        self.notebook.select(self.voice_tab)
        self.pipeline.reload_settings()
        self.pipeline.start(inp, out, meeting=False)
        self.status_var.set("Starting…")

    def _start_meeting(self) -> None:
        speaker = self.speaker_var.get()
        self.meeting.set_active_speaker(speaker)
        inp = self._lang_code(self.meeting_input_lang.get())
        out = self._lang_code(self.meeting_output_lang.get())
        if inp == out:
            messagebox.showwarning("Languages", "Input and output languages must be different.")
            return

        self.settings["meeting_auto_speak"] = self.meeting_auto_speak_var.get()
        self.settings["meeting_show_timestamps"] = self.meeting_timestamps_var.get()
        self.settings["meeting_realtime"] = self.meeting_realtime_var.get()
        self.settings["meeting_source"] = self._meeting_source_key()
        save_settings(self.settings)

        self.meeting.start_session(self.meeting_title_var.get().strip() or "Meeting")
        self.notebook.select(self.meeting_tab)
        if self._meeting_source_key() != "in_app":
            self._open_meeting_browser()
        self.pipeline.reload_settings()
        self.pipeline.start(
            inp,
            out,
            speaker=speaker,
            meeting=True,
            realtime=self.meeting_realtime_var.get(),
        )
        mode = "Real-time" if self.meeting_realtime_var.get() else "Standard"
        self.status_var.set(f"Meeting active ({mode}) — {speaker}")
        self._refresh_meeting_display()

    def _stop_voice(self) -> None:
        self.pipeline.stop()
        self.status_var.set("Stopped")

    def _clear_voice_text(self) -> None:
        self.input_text.delete("1.0", tk.END)
        self.output_text.delete("1.0", tk.END)
        self.emotion_var.set("Emotion: —")
        self.status_var.set("Text cleared")

    def _clear_camera_voice_text(self) -> None:
        self.camera_recognized_text.delete("1.0", tk.END)
        self.camera_translated_text.delete("1.0", tk.END)
        self.status_var.set("Camera text cleared")

    def _start_camera_voice(self) -> None:
        inp = self._lang_code(self.input_lang.get())
        out = self._lang_code(self.output_lang.get())
        if inp == out:
            messagebox.showwarning("Languages", "Input and output languages must be different.")
            return

        if not self.camera.is_open:
            try:
                self._open_camera_preview()
            except Exception:
                pass
            if not self.camera.is_open:
                messagebox.showwarning(
                    "Camera Voice",
                    "Open the camera first, then click Voice Translate.",
                )
                return

        self.notebook.select(self.camera_tab)
        self.pipeline.reload_settings()
        self.pipeline.start(inp, out, meeting=False, camera_voice=True)
        self.status_var.set("Camera + voice listening — speak now")

    def _add_speaker(self) -> None:
        sid = self.meeting.register_speaker()
        values = list(self.speaker_combo["values"]) + [sid]
        self.speaker_combo["values"] = values
        self.speaker_var.set(sid)
        self._refresh_meeting_display()

    def _rename_speaker(self) -> None:
        current = self.speaker_var.get().strip()
        if not current:
            return
        new_name = simpledialog.askstring(
            "Rename Speaker",
            f"New name for '{current}':",
            parent=self.root,
        )
        if not new_name or not new_name.strip():
            return
        try:
            self.meeting.rename_speaker(current, new_name.strip())
            values = [new_name.strip() if v == current else v for v in self.speaker_combo["values"]]
            self.speaker_combo["values"] = values
            self.speaker_var.set(new_name.strip())
            self._refresh_meeting_display()
        except ValueError as exc:
            messagebox.showerror("Rename Speaker", str(exc))

    def _remove_speaker(self) -> None:
        current = self.speaker_var.get()
        try:
            self.meeting.remove_speaker(current)
            values = [v for v in self.speaker_combo["values"] if v != current]
            self.speaker_combo["values"] = values
            self.speaker_var.set(self.meeting._current_speaker)
            self._refresh_meeting_display()
        except ValueError as exc:
            messagebox.showerror("Remove Speaker", str(exc))

    def _refresh_meeting_display(self) -> None:
        show_ts = self.meeting_timestamps_var.get()
        self.meeting_text.delete("1.0", tk.END)
        self.meeting_text.insert(tk.END, self.meeting.get_transcript(include_timestamps=show_ts))
        self.meeting_source_text.delete("1.0", tk.END)
        self.meeting_source_text.insert(tk.END, self.meeting.get_source_lines())
        self.meeting_translated_text.delete("1.0", tk.END)
        self.meeting_translated_text.insert(tk.END, self.meeting.get_translated_lines())
        stats = self.meeting.get_stats()
        mins = int(stats["duration_seconds"]) // 60
        secs = int(stats["duration_seconds"]) % 60
        self.meeting_stats_var.set(
            f"Turns: {stats['turns']} | Speakers: {stats['speakers']} | Duration: {mins:02d}:{secs:02d}"
        )

    def _export_meeting(self) -> None:
        if not self.meeting.turns:
            messagebox.showwarning("Export Meeting", "No meeting transcript to export yet.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
            title="Export meeting transcript",
        )
        if not path:
            return
        self.meeting.export_transcript(Path(path), bilingual=True)
        messagebox.showinfo("Export Meeting", f"Meeting transcript saved to:\n{path}")

    def _clear_meeting(self) -> None:
        self.meeting.clear()
        self.meeting_text.delete("1.0", tk.END)
        self.meeting_source_text.delete("1.0", tk.END)
        self.meeting_translated_text.delete("1.0", tk.END)
        self._refresh_meeting_display()

    def _import_text_file(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[
                ("Text files", "*.txt"),
                ("All files", "*.*"),
            ]
        )
        if not path:
            return

        try:
            content = Path(path).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = Path(path).read_text(encoding="latin-1")

        lines = [line.strip() for line in content.splitlines() if line.strip()]
        if not lines:
            messagebox.showwarning("Import", "The text file is empty.")
            return

        inp = self._lang_code(self.input_lang.get())
        out = self._lang_code(self.output_lang.get())
        if inp == out:
            messagebox.showwarning("Languages", "Input and output languages must be different.")
            return

        self.pipeline.reload_settings()
        self.status_var.set(f"Translating & speaking {len(lines)} line(s)…")
        threading.Thread(
            target=self._import_text_worker,
            args=(lines, inp, out, path),
            daemon=True,
        ).start()

    def _import_text_worker(self, lines: list[str], inp: str, out: str, path: str) -> None:
        speak_lines = bool(self.settings.get("import_speak_lines", True))
        translated_count = 0
        for i, line in enumerate(lines, 1):
            try:
                result = self.pipeline.translate_text(line, inp, out, speak=speak_lines)
                self.root.after(0, lambda r=result: self._append_import_line(r))
                translated_count += 1
            except Exception as exc:
                self.root.after(
                    0,
                    lambda e=exc, l=line: self.output_text.insert(
                        tk.END, f"⚠ {l} → [error: {e}]\n"
                    ),
                )
            self.root.after(
                0,
                lambda n=i, total=len(lines): self.status_var.set(
                    f"Importing line {n}/{total}…"
                ),
            )

        self.root.after(0, lambda: self._finish_import(path, translated_count))

    def _append_import_line(self, result) -> None:
        self.input_text.insert(tk.END, f"{result.source_text}\n")
        emoji = self.emotion.label_emoji(result.emotion)
        mem = " (cached)" if result.from_memory else ""
        self.output_text.insert(tk.END, f"{result.translated_text}{emoji}{mem}\n")

    def _finish_import(self, path: str, translated_count: int) -> None:
        self.status_var.set(f"Imported & spoke {translated_count} line(s)")
        self._refresh_memory()
        messagebox.showinfo(
            "Import complete",
            f"Translated and spoke {translated_count} line(s) from:\n{path}\n\n"
            "Use “Export Translation” to save the result as a text file.",
        )

    def _export_translation(self) -> None:
        source_lines = self.input_text.get("1.0", tk.END).strip().splitlines()
        translated_lines = self.output_text.get("1.0", tk.END).strip().splitlines()
        if not translated_lines:
            messagebox.showwarning(
                "Export",
                "No translated text to export.\n\n"
                "Speak, type text, or use “Import Text File” first.",
            )
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[
                ("Text files", "*.txt"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return

        blocks = []
        for i, translated in enumerate(translated_lines):
            source = source_lines[i] if i < len(source_lines) else ""
            if source:
                blocks.append(f"{source}\n→ {translated}")
            else:
                blocks.append(translated)

        Path(path).write_text("\n\n".join(blocks), encoding="utf-8")
        messagebox.showinfo("Export", f"Translation saved to:\n{path}")

    def _export_subtitles(self) -> None:
        if not self.pipeline.subtitles.lines:
            source_lines = self.input_text.get("1.0", tk.END).strip().splitlines()
            translated_lines = self.output_text.get("1.0", tk.END).strip().splitlines()
            if not translated_lines:
                messagebox.showwarning(
                    "Export SRT",
                    "No subtitles to export.\n\n"
                    "Translate some text first, or use “Export Translation” for a plain text file.",
                )
                return

            path = filedialog.asksaveasfilename(
                defaultextension=".srt",
                filetypes=[("SRT subtitles", "*.srt")],
            )
            if not path:
                return

            blocks = []
            for i, translated in enumerate(translated_lines, 1):
                start = (i - 1) * 3
                end = start + 3
                blocks.append(
                    f"{i}\n"
                    f"{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}\n"
                    f"{translated}\n"
                )
            Path(path).write_text("\n".join(blocks), encoding="utf-8")
            messagebox.showinfo("Export SRT", f"Subtitles saved to:\n{path}")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".srt",
            filetypes=[("SRT subtitles", "*.srt"), ("JSON", "*.json")],
        )
        if not path:
            return
        p = Path(path)
        if p.suffix.lower() == ".json":
            self.pipeline.subtitles.export_json(p)
        else:
            self.pipeline.subtitles.export_srt(p)
        messagebox.showinfo("Export SRT", f"Subtitles saved to:\n{path}")

    def _open_camera_preview(self) -> None:
        if not self.camera.has_camera:
            messagebox.showerror(
                "Camera",
                "Camera support is not installed.\n\n"
                "Run in PowerShell:\n"
                "  .\\setup.ps1 -Camera",
            )
            return

        try:
            self.camera.start_preview()
            self._camera_preview_running = True
            self.status_var.set("Camera preview active")
            self.camera_record_var.set("Video: not recording")
            self._update_camera_preview()
        except Exception as exc:
            messagebox.showerror("Camera", str(exc))
            self.status_var.set("Camera error")

    def _close_camera_preview(self) -> None:
        self._camera_preview_running = False
        if self._camera_recording:
            self._stop_video_recording(silent=True)
        self.camera.stop_preview()
        self.camera_canvas.delete("all")
        self.camera_canvas.create_text(
            420,
            190,
            text="Click “Open Camera” to see yourself here",
            fill="#94a3b8",
            font=("Segoe UI", 12),
            tags="placeholder",
        )
        self._camera_photo = None
        self.camera_record_var.set("Video: not recording")
        self.status_var.set("Camera closed")

    def _show_camera_frame(self, frame) -> None:
        import cv2
        from PIL import Image, ImageTk

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = Image.fromarray(rgb)
        canvas_w = max(self.camera_canvas.winfo_width(), 640)
        canvas_h = max(self.camera_canvas.winfo_height(), 380)
        try:
            resample = Image.Resampling.LANCZOS
        except AttributeError:
            resample = Image.LANCZOS
        image.thumbnail((canvas_w, canvas_h), resample)
        self._camera_photo = ImageTk.PhotoImage(image=image)
        self.camera_canvas.delete("all")
        self.camera_canvas.create_image(
            canvas_w // 2,
            canvas_h // 2,
            image=self._camera_photo,
            anchor=tk.CENTER,
        )

    def _update_camera_preview(self) -> None:
        if not self._camera_preview_running:
            return

        frame = self.camera.read_frame(mirror=True)
        if frame is not None:
            try:
                self._show_camera_frame(frame)
            except Exception:
                pass

        self.root.after(30, self._update_camera_preview)

    def _start_video_recording(self) -> None:
        if not self.camera.is_open:
            messagebox.showwarning("Record Video", "Open the camera first.")
            return
        if self._camera_recording:
            messagebox.showinfo("Record Video", "Already recording. Click “Stop & Save Video”.")
            return

        path = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[
                ("MP4 video", "*.mp4"),
                ("AVI video", "*.avi"),
            ],
            title="Save camera video as",
        )
        if not path:
            return

        use_translated = self.camera_translated_video_var.get()
        try:
            if use_translated:
                self._video_timeline = TranslatedAudioTimeline()
                self.camera.start_recording(
                    path,
                    use_translated_audio=True,
                    timeline=self._video_timeline,
                )
                inp = self._lang_code(self.input_lang.get())
                out = self._lang_code(self.output_lang.get())
                if inp == out:
                    messagebox.showwarning(
                        "Languages",
                        "Set different input/output languages on Voice tab first.",
                    )
                    self.camera.stop_recording(save=False)
                    return
                self.pipeline.reload_settings()
                self.pipeline.start(
                    inp,
                    out,
                    video_record=True,
                    audio_timeline=self._video_timeline,
                    realtime=True,
                )
                self.camera_record_var.set(
                    f"Recording + translating voice → {Path(path).name}"
                )
                self.status_var.set("Recording — speak to dub video in translated voice")
            else:
                self.camera.start_recording(path, use_translated_audio=False)
                self.camera_record_var.set(f"Recording original audio → {Path(path).name}")
                self.status_var.set("Recording video…")
            self._camera_recording = True
        except Exception as exc:
            messagebox.showerror("Record Video", str(exc))

    def _stop_video_recording(self, silent: bool = False) -> None:
        if not self._camera_recording:
            if not silent:
                messagebox.showinfo("Record Video", "No recording in progress.")
            return

        if self.pipeline.video_record_active:
            self.pipeline.stop()
        saved, audio_msg = self.camera.stop_recording(save=True)
        self._camera_recording = False
        self._video_timeline = None
        self.camera_record_var.set("Video: not recording")
        self.status_var.set("Video saved")
        if saved and not silent:
            messagebox.showinfo("Video Saved", f"{audio_msg}\n\nSaved to:\n{saved}")

    def _camera_capture(self) -> None:
        if not self.camera.has_camera:
            messagebox.showerror(
                "Camera",
                "Camera support is not installed.\n\nRun: .\\setup.ps1 -Camera",
            )
            return
        if not self.camera.has_ocr:
            messagebox.showerror(
                "Text Scan (OCR)",
                "OCR is not installed.\n\n"
                "Run: .\\setup.ps1 -Camera\n"
                "Install Tesseract: https://github.com/UB-Mannheim/tesseract/wiki",
            )
            return

        self.notebook.select(self.camera_tab)
        self.status_var.set("Scanning text…")
        self.root.update_idletasks()
        try:
            if not self.camera.is_open:
                self._open_camera_preview()
                self.root.update_idletasks()
            frame = self.camera.capture_frame(mirror=True)
            if frame is not None:
                self._show_camera_frame(frame)
            detections = self.camera.extract_text(frame)
        except Exception as exc:
            messagebox.showerror("Text Scan", str(exc))
            self.status_var.set("Scan error")
            return

        self.pipeline.reload_settings()
        out_lang = self._lang_code(self.output_lang.get())
        inp_lang = self._lang_code(self.input_lang.get())

        self.camera_text.delete("1.0", tk.END)
        if not detections:
            self.camera_text.insert(
                tk.END,
                "No text detected in this frame.\n\n"
                "Tips for better OCR:\n"
                "• Hold printed text (not your face) close to the camera\n"
                "• Use good lighting and a plain background\n"
                "• Keep the text steady and in focus\n"
                "• Try a book, sign, or paper with clear letters\n",
            )
            self.status_var.set("No text found — show printed text to camera")
            return

        blocks = []
        for det in detections:
            try:
                result = self.pipeline.translate_text(
                    det.text, inp_lang, out_lang, speak=False
                )
                translated = result.translated_text
            except Exception as exc:
                translated = f"[error: {exc}]"
            blocks.append(f"{det.text}\n→ {translated}")

        self.camera_text.insert(tk.END, "\n\n".join(blocks))
        self.status_var.set(f"Scanned & translated {len(detections)} text block(s)")

    def _refresh_memory(self) -> None:
        phrases = self.pipeline.memory.get_frequent_phrases()
        self.memory_text.delete("1.0", tk.END)
        if not phrases:
            self.memory_text.insert(tk.END, "No cached phrases yet.\n")
            return
        for src, tgt, hits in phrases:
            self.memory_text.insert(tk.END, f"[{hits}×] {src}\n  → {tgt}\n\n")

    def _clear_memory(self) -> None:
        if messagebox.askyesno("Clear memory", "Delete all cached translations?"):
            self.pipeline.memory.clear()
            self._refresh_memory()

    def _voice_status_text(self) -> str:
        sample = get_voice_sample_path()
        if sample.exists():
            return f"Voice sample: {sample.name} ({sample.stat().st_size // 1024} KB)"
        return "No voice sample — record or upload for cloning"

    def _record_voice(self) -> None:
        sample_path = get_voice_sample_path()

        def progress(msg):
            self.status_var.set(msg)
            self.root.update_idletasks()

        try:
            record_voice_sample(sample_path, duration_seconds=8.0, on_progress=progress)
            self.settings["voice_sample_path"] = str(sample_path)
            save_settings(self.settings)
            self.voice_status_var.set(self._voice_status_text())
            messagebox.showinfo("Voice", "Voice sample recorded! Enable Voice clone in settings.")
        except Exception as exc:
            messagebox.showerror("Voice", str(exc))

    def _upload_voice(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[("Audio", "*.wav *.mp3 *.ogg"), ("All", "*.*")]
        )
        if not path:
            return
        import shutil

        dest = get_voice_sample_path()
        shutil.copy2(path, dest)
        self.settings["voice_sample_path"] = str(dest)
        save_settings(self.settings)
        self.voice_status_var.set(self._voice_status_text())
        messagebox.showinfo("Voice", "Voice sample uploaded!")

    def _save_settings(self) -> None:
        for key, var in self.setting_vars.items():
            raw = var.get()
            if raw in ("True", "False"):
                self.settings[key] = raw == "True"
            else:
                self.settings[key] = raw
        self.settings["voice_profile"] = self.voice_profile_var.get()
        self.settings["offline_whisper_model"] = self.whisper_var.get()
        try:
            self.settings["context_window"] = int(self.context_window_var.get())
        except ValueError:
            self.settings["context_window"] = 5
        self.settings["import_speak_lines"] = self.import_speak_var.get() == "True"
        if hasattr(self, "meeting_auto_speak_var"):
            self.settings["meeting_auto_speak"] = self.meeting_auto_speak_var.get()
        if hasattr(self, "meeting_timestamps_var"):
            self.settings["meeting_show_timestamps"] = self.meeting_timestamps_var.get()
        if hasattr(self, "meeting_realtime_var"):
            self.settings["meeting_realtime"] = self.meeting_realtime_var.get()
        if hasattr(self, "meeting_source_var"):
            self.settings["meeting_source"] = self._meeting_source_key()
        save_settings(self.settings)
        self.pipeline.reload_settings()
        self.mode_label.config(text=f"Mode: {self.settings.get('mode', 'online').upper()}")
        messagebox.showinfo("Settings", f"Saved to {get_data_dir() / 'settings.json'}")

    def _poll_events(self) -> None:
        try:
            while True:
                event = self.event_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _handle_event(self, event: dict) -> None:
        etype = event.get("type")
        if etype == "result":
            result = event["result"]
            emoji = self.emotion.label_emoji(result.emotion)
            mem = " (cached)" if result.from_memory else ""
            source_line = f"{result.source_text}\n"
            output_line = f"{result.translated_text} {emoji}{mem}\n"
            self.input_text.insert(tk.END, source_line)
            self.output_text.insert(tk.END, output_line)

            if self.pipeline.camera_voice_active:
                self.camera_recognized_text.insert(tk.END, source_line)
                self.camera_translated_text.insert(tk.END, output_line)
                self.status_var.set("Camera + voice listening…")
            else:
                self.status_var.set("Listening…")

            self.emotion_var.set(f"Emotion: {result.emotion} {emoji} | Mode: {result.mode}")

            if self.pipeline.meeting_active:
                self.meeting.add_turn(
                    result.source_text,
                    result.translated_text,
                    emotion=result.emotion,
                    speaker_id=self.speaker_var.get(),
                )
                self._refresh_meeting_display()

            self._refresh_memory()
        elif etype == "error":
            self.output_text.insert(tk.END, f"⚠ {event.get('message', 'Error')}\n")
            self.status_var.set(event.get("message", "Error"))
        elif etype == "status":
            self.status_var.set(event.get("message", ""))

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About GJMR² Translate",
            "GJMR² Translate\n"
            "Speak • Translate • Connect\n\n"
            "Features: voice translation, advanced meeting mode,\n"
            "camera with audio video recording, OCR, translation memory,\n"
            "online/offline/hybrid modes, and subtitle export.\n",
        )

    def _on_close(self) -> None:
        if self._camera_recording:
            self.camera.stop_recording(save=True)
        self._close_camera_preview()
        self.pipeline.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def _fmt_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def run_app() -> None:
    LinguaSyncApp().run()
