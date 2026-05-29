import sys
import os

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from audio_processor import transcribe_audio, split_audio

class SplitterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("MP3 Splitter Tool")
        self.root.geometry("720x550")
        
        self.file_path = None
        self.transcript_path = None
        self.transcribe_start_time = None
        self.transcribe_timer_job = None
        
        self.create_widgets()
        
    def create_widgets(self):
        style = ttk.Style()
        style.configure("TButton", padding=6, font=('Helvetica', 10))
        style.configure("TLabel", font=('Helvetica', 10))
        
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # --- Step 1: Select File ---
        step1_frame = ttk.LabelFrame(main_frame, text=" 第一步: 选择 MP3 文件 ", padding="10")
        step1_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.btn_select = ttk.Button(step1_frame, text="浏览文件...", command=self.select_file)
        self.btn_select.pack(side=tk.LEFT, padx=(0, 10))
        
        self.lbl_file = ttk.Label(step1_frame, text="未选择任何文件")
        self.lbl_file.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        # --- Step 2: Transcribe ---
        step2_frame = ttk.LabelFrame(main_frame, text=" 第二步: 语音识别 (Whisper medium) ", padding="10")
        step2_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.btn_transcribe = ttk.Button(step2_frame, text="开始识别", command=self.start_transcribe)
        self.btn_transcribe.pack(side=tk.LEFT, padx=(0, 10))
        
        self.lbl_transcribe_status = ttk.Label(step2_frame, text="尚未开始", foreground="gray")
        self.lbl_transcribe_status.pack(side=tk.LEFT)

        self.transcribe_progress = ttk.Progressbar(step2_frame, mode="indeterminate", length=100)
        self.transcribe_progress.pack(side=tk.LEFT, padx=(12, 0))
        self.transcribe_progress.stop()

        self.lbl_transcribe_elapsed = ttk.Label(step2_frame, text="", foreground="gray")
        self.lbl_transcribe_elapsed.pack(side=tk.LEFT, padx=(8, 0))
        
        # --- Step 3: Split ---
        step3_frame = ttk.LabelFrame(main_frame, text=" 第三步: 分割文件 ", padding="10")
        step3_frame.pack(fill=tk.BOTH, expand=True)
        
        lbl_hint = ttk.Label(step3_frame, text="选择排版后的文稿 (含有空行用于分段):")
        lbl_hint.pack(anchor=tk.W, pady=(0, 5))
        
        file_select_frame = ttk.Frame(step3_frame)
        file_select_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.btn_select_txt = ttk.Button(file_select_frame, text="浏览文稿...", command=self.select_transcript)
        self.btn_select_txt.pack(side=tk.LEFT, padx=(0, 10))
        
        self.lbl_txt_file = ttk.Label(file_select_frame, text="未选择文稿")
        self.lbl_txt_file.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        bottom_split_frame = ttk.Frame(step3_frame)
        bottom_split_frame.pack(fill=tk.X)
        
        self.btn_split = ttk.Button(bottom_split_frame, text="执行分割...", command=self.start_split)
        self.btn_split.pack(side=tk.LEFT, padx=(0, 10))
        
        self.lbl_split_status = ttk.Label(bottom_split_frame, text="", foreground="blue")
        self.lbl_split_status.pack(side=tk.LEFT)
        
    def update_transcribe_status(self, text):
        self.root.after(0, lambda: self.lbl_transcribe_status.config(text=text))

    def update_transcribe_elapsed(self):
        if self.transcribe_start_time is None:
            return

        elapsed = int(time.monotonic() - self.transcribe_start_time)
        minutes, seconds = divmod(elapsed, 60)
        self.lbl_transcribe_elapsed.config(text=f"已用时 {minutes:02d}:{seconds:02d}")
        self.transcribe_timer_job = self.root.after(1000, self.update_transcribe_elapsed)

    def start_transcribe_progress(self):
        self.transcribe_start_time = time.monotonic()
        self.lbl_transcribe_elapsed.config(text="已用时 00:00")
        self.transcribe_progress.start(12)
        self.update_transcribe_elapsed()

    def stop_transcribe_progress(self):
        if self.transcribe_timer_job is not None:
            self.root.after_cancel(self.transcribe_timer_job)
            self.transcribe_timer_job = None
        self.transcribe_start_time = None
        self.transcribe_progress.stop()
        
    def update_split_status(self, text):
        self.root.after(0, lambda: self.lbl_split_status.config(text=text))
        
    def select_file(self):
        file_path = filedialog.askopenfilename(
            title="选择 MP3 文件",
            filetypes=[("MP3 Audio", "*.mp3"), ("All Files", "*.*")]
        )
        if file_path:
            self.file_path = file_path
            self.lbl_file.config(text=os.path.basename(file_path))
            
    def select_transcript(self):
        file_path = filedialog.askopenfilename(
            title="选择排版后的文稿",
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")]
        )
        if file_path:
            self.transcript_path = file_path
            self.lbl_txt_file.config(text=os.path.basename(file_path))
            
    def start_transcribe(self):
        if not self.file_path:
            messagebox.showwarning("警告", "请先选择一个 MP3 文件！")
            return
            
        self.btn_transcribe.config(state=tk.DISABLED)
        self.start_transcribe_progress()
        output_txt_path = os.path.splitext(self.file_path)[0] + "_transcript.txt"
        
        def worker():
            try:
                transcribe_audio(self.file_path, output_txt_path, "medium", self.update_transcribe_status)
                self.root.after(0, lambda: messagebox.showinfo("成功", "识别完成！文稿已自动打开。"))
            except Exception as e:
                self.update_transcribe_status("识别发生错误")
                self.root.after(0, lambda: messagebox.showerror("错误", f"识别过程中发生错误:\n{e}"))
            finally:
                self.root.after(0, self.stop_transcribe_progress)
                self.root.after(0, lambda: self.btn_transcribe.config(state=tk.NORMAL))
                
        threading.Thread(target=worker, daemon=True).start()
        
    def start_split(self):
        if not self.file_path:
            messagebox.showwarning("警告", "请先选择一个 MP3 文件！")
            return
            
        if not self.transcript_path:
            messagebox.showwarning("警告", "请先选择排版后的文稿！")
            return
            
        output_dir = filedialog.askdirectory(title="选择分割文件的保存目录")
        if not output_dir:
            return
            
        self.btn_split.config(state=tk.DISABLED)
        
        def worker():
            try:
                split_audio(self.file_path, self.transcript_path, output_dir, self.update_split_status)
                self.root.after(0, lambda: messagebox.showinfo("成功", "所有片段已成功分割并保存！"))
            except Exception as e:
                self.update_split_status("分割发生错误")
                self.root.after(0, lambda: messagebox.showerror("错误", f"分割过程中发生错误:\n{e}"))
            finally:
                self.root.after(0, lambda: self.btn_split.config(state=tk.NORMAL))
                self.update_split_status("")
                
        threading.Thread(target=worker, daemon=True).start()

if __name__ == "__main__":
    root = tk.Tk()
    app = SplitterApp(root)
    root.mainloop()
