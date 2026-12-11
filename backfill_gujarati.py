import os
import re
import sys
import json
import time
import subprocess
from dotenv import load_dotenv
from groq import Groq
from google import genai
from google.genai import types

load_dotenv()

INDEX_FILE = "baps_video_index.json"

groq_keys_env = os.getenv("GROQ_API_KEYS", os.getenv("GROQ_API_KEY", ""))
groq_api_keys = [k.strip() for k in groq_keys_env.split(",") if k.strip()]
current_groq_idx = 0

gemini_keys_env = os.getenv("GEMINI_API_KEYS", os.getenv("GEMINI_API_KEY", ""))
gemini_api_keys = [k.strip() for k in gemini_keys_env.split(",") if k.strip()]
current_gemini_idx = 0

GROQ_MODELS = ("qwen/qwen3.8-27b", "openai/gpt-oss-120b", "openai/gpt-oss-20b")


def get_groq_client():
    if not groq_api_keys:
        return None
    return Groq(api_key=groq_api_keys[current_groq_idx], max_retries=0, timeout=20.0)


def get_gemini_client():
    if not gemini_api_keys:
        return None
    return genai.Client(
        api_key=gemini_api_keys[current_gemini_idx],
        http_options=types.HttpOptions(timeout=20000),
    )


def rotate_groq():
    global current_groq_idx
    if not groq_api_keys:
        return False
    current_groq_idx = (current_groq_idx + 1) % len(groq_api_keys)
    return current_groq_idx != 0


def rotate_gemini():
    global current_gemini_idx
    if not gemini_api_keys:
        return False
    current_gemini_idx = (current_gemini_idx + 1) % len(gemini_api_keys)
    return current_gemini_idx != 0


def _clean_gujarati(text):
    if not text or not isinstance(text, str):
        return ""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    if any("\u0a80" <= ch <= "\u0aff" for ch in cleaned):
        return cleaned
    return ""


def _parse_json(text):
    cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL).strip()
    cleaned = cleaned.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(cleaned)


def translate_batch_to_gujarati(batch_dict):
    """Translate a dict {vid_id: summary_en} in a single JSON LLM call."""
    if not batch_dict:
        return {}
    prompt = (
        "You are an expert translator specializing in BAPS Swaminarayan spiritual discourses.\n"
        "Translate each English discourse summary in the input JSON object into natural, fluent, reverent Gujarati.\n"
        "Return ONLY a valid JSON object mapping the EXACT same video IDs to their Gujarati translation strings (no English, no markdown):\n\n"
        + json.dumps(batch_dict, ensure_ascii=False)
    )

    if groq_api_keys:
        for model_name in GROQ_MODELS:
            for _ in range(len(groq_api_keys)):
                groq_client = get_groq_client()
                try:
                    resp = groq_client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=model_name,
                        temperature=0.1,
                        response_format={"type": "json_object"},
                    )
                    parsed = _parse_json(resp.choices[0].message.content)
                    if isinstance(parsed, dict):
                        out = {k: _clean_gujarati(v) for k, v in parsed.items() if _clean_gujarati(v)}
                        if out:
                            return out
                except Exception as e:
                    if "429" in str(e):
                        rotate_groq()
                    else:
                        rotate_groq()

    if gemini_api_keys:
        for _ in range(len(gemini_api_keys)):
            gemini_client = get_gemini_client()
            try:
                resp = gemini_client.models.generate_content(
                    model="gemini-3.5-flash",
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                parsed = _parse_json(resp.text)
                if isinstance(parsed, dict):
                    out = {k: _clean_gujarati(v) for k, v in parsed.items() if _clean_gujarati(v)}
                    if out:
                        return out
            except Exception as e:
                if "429" in str(e):
                    rotate_gemini()
                else:
                    rotate_gemini()
    return {}


def translate_to_gujarati(summary_en):
    if not summary_en or not summary_en.strip():
        return None
    prompt = (
        "You are an expert translator specializing in BAPS Swaminarayan spiritual discourses.\n"
        "Translate the following discourse summary into natural, fluent, and reverent Gujarati.\n"
        "Return ONLY the Gujarati translation text with no preamble, thinking tags, or English explanation:\n\n"
        f"{summary_en}"
    )

    if groq_api_keys:
        for model_name in GROQ_MODELS:
            for _ in range(len(groq_api_keys)):
                groq_client = get_groq_client()
                try:
                    resp = groq_client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=model_name,
                        temperature=0.1,
                    )
                    cleaned = _clean_gujarati(resp.choices[0].message.content)
                    if cleaned:
                        return cleaned
                except Exception:
                    rotate_groq()

    if gemini_api_keys:
        for _ in range(len(gemini_api_keys)):
            gemini_client = get_gemini_client()
            try:
                resp = gemini_client.models.generate_content(
                    model="gemini-3.5-flash",
                    contents=prompt,
                )
                cleaned = _clean_gujarati(resp.text)
                if cleaned:
                    return cleaned
            except Exception:
                rotate_gemini()

    return None


def _git_sync(total_gu, total_db):
    try:
        subprocess.run(["git", "add", INDEX_FILE], check=True)
        res = subprocess.run(["git", "diff-index", "--quiet", "HEAD"])
        if res.returncode != 0:
            msg = f"chore(database): backfilled Gujarati summaries ({total_gu}/{total_db})"
            subprocess.run(["git", "commit", "-m", msg], check=True)
            pull = subprocess.run(["git", "pull", "--rebase", "origin", "main"])
            if pull.returncode != 0:
                subprocess.run(["git", "rebase", "--abort"], check=False)
                return
            subprocess.run(["git", "push", "origin", "main"], check=True)
            print(f"  [GIT AUTO-SYNC] Pushed Gujarati progress ({total_gu}/{total_db}) to GitHub!")
    except Exception as e:
        print(f"  [GIT AUTO-SYNC WARNING] {e}")


def main(max_translations=None, batch_size=5, auto_sync=False):
    if not os.path.exists(INDEX_FILE):
        print("Database file not found.")
        return 0

    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    to_translate = [
        vid_id for vid_id, info in data.items()
        if (not info.get("summary_gu") or not info.get("summary_gu", "").strip())
        and info.get("summary") and info.get("summary", "").strip()
    ]
    if max_translations is not None:
        to_translate = to_translate[:max_translations]

    print(f"Total videos needing Gujarati translation: {len(to_translate)} / {len(data)}")
    if not to_translate:
        return 0

    count = 0
    for i in range(0, len(to_translate), batch_size):
        chunk_ids = to_translate[i : i + batch_size]
        batch_input = {vid_id: data[vid_id]["summary"] for vid_id in chunk_ids}
        batch_out = translate_batch_to_gujarati(batch_input)

        if not batch_out:
            print("  -> Rate limits hit across models; cooling down 15s and retrying batch...")
            time.sleep(15)
            batch_out = translate_batch_to_gujarati(batch_input)

        for vid_id in chunk_ids:
            gu_text = batch_out.get(vid_id)
            if not gu_text:
                gu_text = translate_to_gujarati(data[vid_id]["summary"])
            if gu_text:
                data[vid_id]["summary_gu"] = gu_text
                count += 1

        with open(INDEX_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        print(f"  -> [PROGRESS] {count}/{len(to_translate)} Gujarati translations saved!")
        if auto_sync and count > 0 and count % 100 == 0:
            total_gu = sum(1 for v in data.values() if v.get("summary_gu") and v.get("summary_gu").strip())
            _git_sync(total_gu, len(data))
        time.sleep(0.3)

    if auto_sync and count > 0:
        total_gu = sum(1 for v in data.values() if v.get("summary_gu") and v.get("summary_gu").strip())
        _git_sync(total_gu, len(data))

    print(f"Done! Successfully translated {count} videos.")
    return count


if __name__ == "__main__":
    main(auto_sync="--sync" in sys.argv)
