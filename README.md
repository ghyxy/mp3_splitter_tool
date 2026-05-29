# MP3 Splitter Tool

A small Windows desktop tool for transcribing English MP3 audio with word-level timestamps and splitting the audio into multiple MP3 files by blank-line-separated transcript blocks.

The tool is useful for narrated children stories, dialogue audio, read-aloud material, and point-reading package preparation.

## Features

- Select an input MP3 file from a Tkinter GUI.
- Transcribe audio with `whisper-timestamped`.
- Export a timestamped transcript such as:

  ```text
  [00:02.92 - 00:05.30] Checking my height and weight
  [00:06.20 - 00:08.20] Gemma say hello to the nurse
  ```

- Edit the transcript manually and insert blank lines where each output segment should end.
- Split the original MP3 into numbered MP3 parts according to those blank-line blocks.
- Adds small cut padding to reduce clipped starts and endings.
- Uses accurate FFmpeg re-encoding instead of MP3 frame copy.
- Shows an indeterminate progress bar and elapsed time during transcription.

## Requirements

- Windows
- Python 3.10 or newer
- FFmpeg
- NVIDIA GPU is recommended for Whisper speed, but CPU can work more slowly.

## Install

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

Install Python dependencies:

```powershell
pip install -r requirements.txt
```

For CUDA GPU acceleration, install a CUDA-enabled PyTorch build that matches your system. For example:

```powershell
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
pip install whisper-timestamped
```

## FFmpeg Setup

The app looks for FFmpeg in this order:

1. `MP3_SPLITTER_FFMPEG` environment variable
2. `ffmpeg` available on `PATH`
3. `ffmpeg.exe` placed next to `main.py`
4. Common Windows install paths such as `C:\Program Files\ffmpeg\bin\ffmpeg.exe`

If FFmpeg is not on `PATH`, you can set:

```powershell
$env:MP3_SPLITTER_FFMPEG="C:\path\to\ffmpeg.exe"
python main.py
```

## Run

```powershell
python main.py
```

## Workflow

1. Choose an MP3 file.
2. Click `开始识别` to generate a timestamped transcript.
3. Review the transcript and insert blank lines between sections.
4. Select the edited transcript.
5. Click `执行分割` and choose an output directory.

Each blank-line-separated block becomes one output MP3 file.

## What Not To Commit

The repository should not include:

- Whisper model files under `model_cache/`
- Python bytecode under `__pycache__/`
- Source audio files such as `.mp3`
- Generated transcripts such as `*_transcript.txt`
- Generated split output folders

These are covered by `.gitignore`.
