import os
import re
import shutil
import subprocess
import torch
import whisper_timestamped as whisper

CUT_LEAD_IN_MS = 150
CUT_TAIL_MS = 300
PAUSE_SPLIT_SECONDS = 0.65
SENTENCE_ENDINGS = (".", "?", "!")
FORWARD_ATTACH_WORDS = {"a", "an", "the", "to", "and", "i"}
MAX_FORWARD_ATTACH_GAP = 2.5
WHISPER_CACHE_DIR = os.path.join(os.path.dirname(__file__), "model_cache")
FFMPEG_CANDIDATES = (
    os.path.join(os.path.dirname(__file__), "ffmpeg.exe"),
    r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
    r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
)

def get_ffmpeg_path():
    env_ffmpeg_path = os.environ.get("MP3_SPLITTER_FFMPEG")
    if env_ffmpeg_path and os.path.exists(env_ffmpeg_path):
        return env_ffmpeg_path

    ffmpeg_path = shutil.which("ffmpeg")
    if ffmpeg_path:
        return ffmpeg_path

    for candidate in FFMPEG_CANDIDATES:
        if os.path.exists(candidate):
            return candidate

    return "ffmpeg"

def format_time(seconds):
    """Convert seconds to MM:SS.ms format for readability"""
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{int(h):02d}:{int(m):02d}:{s:05.2f}"
    return f"{int(m):02d}:{s:05.2f}"

def clean_word_text(text):
    text = re.sub(r"\s+([,.?!:;])", r"\1", text)
    text = re.sub(r"\s+n't\b", "n't", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+('s|'re|'ve|'ll|'d|'m)\b", r"\1", text, flags=re.IGNORECASE)
    return text.strip()

def make_line(words):
    return {
        "start": words[0]["start"],
        "end": words[-1]["end"],
        "text": clean_word_text(" ".join(item["token"] for item in words)),
        "words": words,
    }

def iter_sentence_line_words(segment):
    words = [
        {
            "token": (word.get("text") or word.get("word") or "").strip(),
            "start": word["start"],
            "end": word["end"],
        }
        for word in segment.get("words", [])
        if word.get("start") is not None and word.get("end") is not None
    ]
    words = [word for word in words if word["token"]]
    if not words:
        yield [{
            "token": segment["text"].strip(),
            "start": segment["start"],
            "end": segment["end"],
        }]
        return

    current_words = []
    current_end = None

    for word in words:
        if current_words and word["start"] - current_end >= PAUSE_SPLIT_SECONDS:
            yield current_words
            current_words = []
            current_end = None

        current_end = word["end"]
        current_words.append(word)

        if word["token"].rstrip('"\' )]}').endswith(SENTENCE_ENDINGS):
            yield current_words
            current_words = []
            current_end = None

    if current_words:
        yield current_words

def normalize_transcript_lines(lines):
    normalized = []

    for line in lines:
        if normalized and line["words"]:
            previous = normalized[-1]
            if previous["words"]:
                trailing_word = previous["words"][-1]
                trailing_token = trailing_word["token"].strip(".,?!:;").lower()
                gap = line["start"] - trailing_word["end"]
                if trailing_token in FORWARD_ATTACH_WORDS and gap <= MAX_FORWARD_ATTACH_GAP:
                    previous["words"] = previous["words"][:-1]
                    line["words"] = [trailing_word] + line["words"]

                    if previous["words"]:
                        normalized[-1] = make_line(previous["words"])
                    else:
                        normalized.pop()
                    line = make_line(line["words"])

        normalized.append(line)

    return normalized

def collect_transcript_lines(result):
    lines = []
    for segment in result["segments"]:
        for words in iter_sentence_line_words(segment):
            lines.append(make_line(words))
    return normalize_transcript_lines(lines)

def transcribe_audio(file_path, output_txt_path, model_name="medium", callback=None):
    if callback: callback("正在加载 Whisper 模型 (首次加载可能需要几分钟)...")
    
    device = "cuda" if torch.cuda.is_available() else "cpu"
    os.makedirs(WHISPER_CACHE_DIR, exist_ok=True)
    model = whisper.load_model(model_name, device=device, download_root=WHISPER_CACHE_DIR)
    
    if callback: callback("正在读取音频并进行识别，请耐心等待...")
    ffmpeg_path = get_ffmpeg_path()
    os.environ["PATH"] = os.path.dirname(ffmpeg_path) + os.pathsep + os.environ.get("PATH", "")
    audio = whisper.load_audio(file_path)
    result = whisper.transcribe(
        model,
        audio,
        language="en",
        beam_size=5,
        best_of=5,
        temperature=0,
    )
    
    if callback: callback("正在格式化输出...")
    
    with open(output_txt_path, "w", encoding="utf-8") as f:
        for line in collect_transcript_lines(result):
            start = format_time(line["start"])
            end = format_time(line["end"])
            f.write(f"[{start} - {end}] {line['text']}\n")
            
    if callback: callback("识别完成！")
    
    try:
        os.startfile(output_txt_path)
    except OSError:
        pass

def parse_time_to_ms(time_str):
    time_str = time_str.strip()
    if not time_str: return None
    try:
        parts = time_str.replace(',', '.').split(':')
        seconds = 0
        if len(parts) == 1:
            seconds = float(parts[0])
        elif len(parts) == 2:
            seconds = int(parts[0]) * 60 + float(parts[1])
        elif len(parts) == 3:
            seconds = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        return int(seconds * 1000)
    except Exception as e:
        print(f"Error parsing time {time_str}: {e}")
        return None

def split_audio(file_path, transcript_path, output_dir, callback=None):
    if callback: callback("正在解析文稿...")
    
    try:
        with open(transcript_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        raise Exception(f"无法读取文稿文件: {e}")
        
    blocks = []
    current_block = []
    
    # 正则匹配时间戳，形如 [00:00.30 - 00:01.30]
    pattern = re.compile(r'\[([\d:\.]+) - ([\d:\.]+)\]')
    
    for line in lines:
        line = line.strip()
        if not line:
            if current_block:
                blocks.append(current_block)
                current_block = []
            continue
            
        match = pattern.search(line)
        if match:
            start_str = match.group(1)
            end_str = match.group(2)
            current_block.append((start_str, end_str))
            
    if current_block:
        blocks.append(current_block)
        
    if not blocks:
        raise Exception("文稿中没有找到任何有效的时间戳段落，请检查格式！")
        
    if callback: callback(f"文稿解析完毕，共发现 {len(blocks)} 个段落。开始切分...")
    
    base_name = os.path.splitext(os.path.basename(file_path))[0]
    
    for i, block in enumerate(blocks):
        # 取段落第一句的开始时间和最后一句的结束时间
        start_str = block[0][0]
        end_str = block[-1][1]
        
        start_ms = parse_time_to_ms(start_str)
        end_ms = parse_time_to_ms(end_str)
        
        if start_ms is None or end_ms is None:
            continue
            
        start_ms = max(0, start_ms - CUT_LEAD_IN_MS)
        end_ms = end_ms + CUT_TAIL_MS

        start_sec = start_ms / 1000.0
        end_sec = end_ms / 1000.0
        duration_sec = max(0.01, end_sec - start_sec)
        
        out_filename = f"{base_name}_part_{i+1:03d}.mp3"
        out_filepath = os.path.join(output_dir, out_filename)
        
        cmd = [
            get_ffmpeg_path(),
            "-y",
            "-i", file_path,
            "-ss", str(start_sec),
            "-t", str(duration_sec),
            "-c:a", "libmp3lame",
            "-q:a", "2",
            out_filepath,
        ]
        
        if callback: callback(f"正在导出: {out_filename}...")
        
        try:
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creationflags)
        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.decode('utf-8', errors='ignore')
            raise Exception(f"导出第 {i+1} 段时 FFmpeg 报错:\n{err_msg}")
        except FileNotFoundError:
            raise Exception("系统找不到 FFmpeg！请确保 FFmpeg 已安装并添加到系统环境变量 PATH 中。")

    if callback: callback("全部分割完成！")
