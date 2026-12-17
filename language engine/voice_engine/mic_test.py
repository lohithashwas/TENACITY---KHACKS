"""Step 1: laptop mic -> Whisper -> JSON. Audio is kept in memory, never saved."""
import argparse, json, os, sys, time
from pathlib import Path
import numpy as np

LANGS = ["ta", "hi", "te", "ml", "kn", "en"]
RATE = 16000
MIN_CONFIDENCE = 0.35
MODEL_DIR = Path(__file__).parent / "models"
MEDICAL_PROMPT = (
    "fever, headache, cough, cold, sore throat, breathing, chest pain, stomach pain, "
    "vomiting, diarrhoea, eye pain, dizziness, காய்ச்சல், தலைவலி, இருமல், சளி, மூச்சு, நெஞ்சு வலி, வயிற்று வலி, கண் வலி"
)


def add_nvidia_dlls():
    """Let Windows find the CUDA DLLs installed by pip."""
    if os.name != "nt":
        return
    try:
        import nvidia
    except ImportError:
        return
    for root in nvidia.__path__:
        for bin_dir in Path(root).glob("*/bin"):
            os.add_dll_directory(str(bin_dir))
            os.environ["PATH"] = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"


def load_model(name, offline):
    from faster_whisper import WhisperModel
    for device, compute in (("cuda", "int8_float16"), ("cpu", "int8")):
        try:
            model = WhisperModel(name, device=device, compute_type=compute,
                                 download_root=str(MODEL_DIR), local_files_only=offline)
            # Warm-up: GPU library problems often appear only at first use.
            segments, _ = model.transcribe(np.zeros(RATE, dtype=np.float32), language="en")
            list(segments)
            print(f"Model ready on {device.upper()}", file=sys.stderr)
            return model
        except Exception as exc:
            print(f"{device.upper()} failed: {exc}", file=sys.stderr)
    sys.exit("Could not load the model. Please share the messages above.")


def record():
    import sounddevice as sd
    chunks = []
    input("\nPress Enter to start speaking...")
    with sd.InputStream(samplerate=RATE, channels=1, dtype="float32",
                        callback=lambda data, *_: chunks.append(data.copy())):
        input("Recording... press Enter to stop.")
    return np.concatenate(chunks)[:, 0] if chunks else np.zeros(0, dtype=np.float32)


def transcribe(model, name, audio, language=None):
    start = time.time()
    result = {
        "status": "success", "task": "speech_to_text",
        "language_mode": "manual" if language else "automatic",
        "detected_language": None, "language_confidence": None,
        "transcription": {"original_text": ""},
        "metadata": {"model": name, "processing_time_ms": 0,
                     "audio_duration_ms": int(len(audio) / RATE * 1000)},
        "error": None,
    }

    def finish(status="success", code=None, message=None):
        result["status"] = status
        if code:
            result["error"] = {"code": code, "message": message}
        result["metadata"]["processing_time_ms"] = int((time.time() - start) * 1000)
        return result

    if len(audio) < RATE // 3 or np.abs(audio).max() < 0.004:
        return finish("error", "NO_SPEECH", "Recording is too short or too quiet.")

    # Single-pass transcribe (much faster than running detect_language separately) with medical prompt biasing.
    lang = language if language in LANGS else None
    segments, info = model.transcribe(
        audio, language=lang, task="transcribe",
        beam_size=2, vad_filter=True,
        initial_prompt=MEDICAL_PROMPT,
        condition_on_previous_text=False,
    )
    if lang is None and info is not None:
        result["detected_language"] = info.language if info.language in LANGS else "en"
        result["language_confidence"] = round(float(getattr(info, "language_probability", 1.0)), 3)
    else:
        result["detected_language"] = lang
        result["language_confidence"] = 1.0

    text = " ".join(s.text.strip() for s in segments).strip()
    if not text:
        return finish("error", "NO_SPEECH", "No speech was recognised.")
    result["transcription"]["original_text"] = text
    return finish()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--language", choices=LANGS, help="omit for automatic detection")
    parser.add_argument("--model", default="large-v3-turbo")
    parser.add_argument("--offline", action="store_true", help="never download")
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    add_nvidia_dlls()
    model = load_model(args.model, args.offline)
    try:
        while True:
            output = transcribe(model, args.model, record(), args.language)
            print(json.dumps(output, ensure_ascii=False, indent=2))
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")


if __name__ == "__main__":
    main()
