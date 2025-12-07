import threading
import time
import os
import sounddevice as sd
import soundfile as sf
import requests
import tkinter as tk
from tkinter import ttk, messagebox

# ----------------- CONFIG -----------------
API_TOKEN = "d99e136e8fd349b8d067187829ecbaf6"   
DURATION = 8                          
FS = 48000                         
DEVICE_ID = 16                        
OUTPUT_FILE = "record.wav"
FLOWCHART_PATH = "/mnt/data/flowchart.png"  
# ------------------------------------------

class MusicRecognizerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🎵 Swar")
        self.geometry("520x360")
        self.resizable(False, False)
        self.create_widgets()

    def create_widgets(self):
        pad = 12
        header = tk.Label(self, text="Swar", font=("Segoe UI", 18, "bold"))
        header.pack(pady=(10, 4))

        sub = tk.Label(self, text="Every Song Has a Name — Find It.", font=("Segoe UI", 9))
        sub.pack(pady=(0, 10))

        # Controls frame
        controls = tk.Frame(self)
        controls.pack(pady=(0, 8))

        self.record_btn = ttk.Button(controls, text="● Record 8s", command=self.on_record_clicked)
        self.record_btn.grid(row=0, column=0, padx=6)

    

        self.abort_btn = ttk.Button(controls, text="Abort", command=self.abort_recording, state="disabled")
        self.abort_btn.grid(row=0, column=2, padx=6)

        # Progress bar + status
        self.progress = ttk.Progressbar(self, orient="horizontal", length=460, mode="determinate", maximum=DURATION*10)
        self.progress.pack(pady=(6,4))

        self.status_var = tk.StringVar(value="Ready")
        status = tk.Label(self, textvariable=self.status_var, font=("Segoe UI", 10))
        status.pack()

        # Result card
        card = tk.Frame(self, relief="groove", borderwidth=1, padx=12, pady=10)
        card.pack(fill="x", padx=12, pady=(12,6))

        self.title_var = tk.StringVar(value="Title: —")
        self.artist_var = tk.StringVar(value="Artist: —")
        self.album_var = tk.StringVar(value="Album: —")
        self.release_var = tk.StringVar(value="Release: —")
        self.link_var = tk.StringVar(value="Link: —")

        tk.Label(card, textvariable=self.title_var, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(card, textvariable=self.artist_var, font=("Segoe UI", 10)).pack(anchor="w", pady=(4,0))
        tk.Label(card, textvariable=self.album_var, font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(card, textvariable=self.release_var, font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(card, textvariable=self.link_var, font=("Segoe UI", 9, "underline"), fg="blue").pack(anchor="w", pady=(6,0))

        
        footer = tk.Label(self, text="Tip: Play the song on your PC (not phone) for best accuracy.", font=("Segoe UI", 8))
        footer.pack(side="bottom", pady=(6,8))

        
        self._stop_flag = False
        self._thread = None


    def abort_recording(self):
        self._stop_flag = True
        self.abort_btn.config(state="disabled")
        self.status_var.set("Abort requested — stopping...")

    def on_record_clicked(self):
        if API_TOKEN == "YOUR_AUDD_API_KEY_HERE" or not API_TOKEN.strip():
            messagebox.showwarning("API key missing", "Please set your AudD API_KEY in the script before recording.")
            return

        
        self.record_btn.config(state="disabled")
        self.abort_btn.config(state="normal")
        self.status_var.set(f"Preparing to record {DURATION} seconds...")
        self.progress['value'] = 0
        self._stop_flag = False

        
        self._thread = threading.Thread(target=self.record_and_recognize, daemon=True)
        self._thread.start()
        self.after(100, self._poll_progress)

    def _poll_progress(self):
        
        if self._thread and self._thread.is_alive():
            self.progress['value'] = getattr(self, "_progress_counter", 0)
            
            self.after(100, self._poll_progress)
        else:
        
            self.progress['value'] = getattr(self, "_progress_counter", 0)
            self.record_btn.config(state="normal")
            self.abort_btn.config(state="disabled")

    def record_and_recognize(self):
        try:
            self._progress_counter = 0
        
            frames = int(DURATION * FS)
            block = int(FS / 10)  # 0.1 second blocks for visual progress
            recorded = []

            
            def callback(indata, frames_count, time_info, status):
                
                if status:
                    
                    pass
                recorded.append(indata.copy())

            
            with sd.InputStream(samplerate=FS, channels=1, dtype='int16', device=DEVICE_ID, blocksize=block, callback=callback):
                self.status_var.set("Recording...")
                chunks_needed = int(DURATION * 10)
                for i in range(chunks_needed):
                    if self._stop_flag:
                        self.status_var.set("Aborted by user.")
                        return
                    time.sleep(0.1)
                    self._progress_counter = i+1
                # after loop finishes, InputStream context closes and callback has appended recorded frames

            # Concatenate recorded numpy arrays
            import numpy as np
            if len(recorded) == 0:
                self.status_var.set("No audio captured.")
                return
            audio = np.concatenate(recorded, axis=0)
            # save to wave (soundfile expects shape (Nsamples, channels))
            sf.write(OUTPUT_FILE, audio, FS)
            self.status_var.set("Recording saved. Sending...")
            # Upload to AudD
            result = self._send_to_audd(OUTPUT_FILE)
            # Update UI
            self._show_result(result)
        except Exception as e:
            self.status_var.set("Error occurred.")
            messagebox.showerror("Error", f"An error occurred:\n{e}")
        finally:
            self.record_btn.config(state="normal")
            self.abort_btn.config(state="disabled")

    def _send_to_audd(self, filepath):
        try:
            with open(filepath, "rb") as f:
                files = {"file": f}
                data = {"api_token": API_TOKEN, "return": "timecode,apple_music,spotify"}
                
                resp = requests.post("https://api.audd.io/", data=data, files=files, timeout=60)
                return resp.json()
        except requests.exceptions.RequestException as e:
            return {"status": "error", "message": str(e)}

    def _show_result(self, data):
        if not data or data.get("result") is None:
            self.status_var.set("No match found.")
            self.title_var.set("Title: —")
            self.artist_var.set("Artist: —")
            self.album_var.set("Album: —")
            self.release_var.set("Release: —")
            self.link_var.set("Link: —")
            return

        r = data["result"]
        self.status_var.set("Match found!")
        self.title_var.set(f"Title: {r.get('title', 'Unknown')}")
        self.artist_var.set(f"Artist: {r.get('artist', 'Unknown')}")
        self.album_var.set(f"Album: {r.get('album', 'Unknown')}")
        self.release_var.set(f"Release: {r.get('release_date', 'Unknown')}")
        link = r.get("song_link") or r.get("spotify", {}).get("external_urls", {}).get("spotify", "N/A")
        self.link_var.set(f"Link: {link}")

if __name__ == "__main__":
    app = MusicRecognizerApp()
    app.mainloop()
