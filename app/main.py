from fastapi.middleware.cors import CORSMiddleware
import asyncio
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import base64
import time
import urllib.error
import urllib.request
import io
import os
import json
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from google import genai
from google.genai import types


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)

MODEL_PATH = ROOT / "models/leaf.onnx"  # your fine-tuned MobileNetV2, converted from best_model.keras
CLASS_MAP_PATH = ROOT / "models/mobilenetv2_v3/class_indices.json"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
OPENROUTER_FALLBACK_MODELS = [
    m.strip() for m in os.getenv("OPENROUTER_FALLBACK_MODELS", "").split(",") if m.strip()
]

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")

# These IDs were observed returning invalid/unavailable responses. Ignore them
# even if they remain in an old .env file.
_UNAVAILABLE_OPENROUTER_MODELS = {
    "qwen/qwen2.5-vl-7b-instruct:free",
    "google/gemma-3-27b-it:free",
    "meta-llama/llama-4-scout:free",
    "openrouter/free",
}


def _usable_openrouter_models():
    configured = [m.strip() for m in (OPENROUTER_MODEL or "").split(",") if m.strip()]
    configured += [m for m in OPENROUTER_FALLBACK_MODELS if m not in configured]
    return list(dict.fromkeys(
        m for m in configured if m.lower() not in _UNAVAILABLE_OPENROUTER_MODELS
    ))


def groq_text(prompt, max_tokens=700, temperature=0.3, image=None, json_mode=False):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is missing")
    payload = {
        "model": GROQ_MODEL,
        "messages": [{"role": "user", "content": prompt if image is None else [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}},
        ]}],
        "max_completion_tokens": min(int(max_tokens), 700),
        "temperature": temperature,
    }
    extras = {"reasoning_effort": "none"}  # answer directly, no long thinking
    if json_mode:
        extras["response_format"] = {"type": "json_object"}

    # If the model rejects an optional setting (HTTP 400), try once without them.
    for body in ({**payload, **extras}, payload):
        request = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "GroworaAI/2.1",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = (result["choices"][0]["message"].get("content") or "").strip()
            text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
            if not text:
                raise RuntimeError("Groq returned empty content")
            print("Groq success:", GROQ_MODEL)
            return text
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:400]
            print("Groq HTTP", e.code, detail)
            if e.code != 400:
                break
    raise RuntimeError("Groq request failed")


def _extract_openrouter_text(result):
    choices = result.get("choices") or []
    if not choices:
        raise RuntimeError("OpenRouter returned no choices: " + str(result)[:300])
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, list):
        content = "".join(x.get("text", "") for x in content if isinstance(x, dict))
    if isinstance(content, str) and content.strip():
        return content.strip()
    raise RuntimeError("OpenRouter returned empty content (finish_reason=%s)" % choices[0].get("finish_reason"))


def openrouter_text(prompt, max_tokens=700, temperature=0.3, image=None, model_name=None):
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is missing")
    if not model_name:
        models = _usable_openrouter_models()
        if not models:
            raise RuntimeError("No OpenRouter model configured")
        last_error = None
        for candidate in models:
            try:
                return openrouter_text(prompt, max_tokens, temperature, image, candidate)
            except Exception as exc:
                last_error = exc
        raise RuntimeError("All OpenRouter models failed: %s" % last_error)

    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt if image is None else [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(image).decode()}},
        ]}],
        "max_tokens": min(int(max_tokens), 700),
        "temperature": temperature,
        "reasoning": {"exclude": True, "effort": "low"},
    }
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://leaflensai.onrender.com",
            "X-Title": "Growora AI",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))
        text = _extract_openrouter_text(result)
        print("OpenRouter success:", model_name)
        return text
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:400]
        print("OpenRouter HTTP", exc.code, "on", model_name, body)
        raise RuntimeError("HTTP %s on %s" % (exc.code, model_name)) from exc


def _parse_json_response(text):
    text = re.sub(r"^```(?:json)?\s*", "", text.strip())
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        first, last = text.find("{"), text.rfind("}")
        if first < 0 or last <= first:
            raise
        return json.loads(text[first:last + 1])


def _race_backup_models(prompt, image):
    jobs = {}
    if GROQ_API_KEY:
        jobs["groq"] = lambda: groq_text(
            prompt, max_tokens=650, temperature=0.2, image=image, json_mode=True
        )

    if OPENROUTER_API_KEY:
        models = _usable_openrouter_models()[:2]  # cap parallel requests and avoid stale IDs
        for model_name in models:
            jobs["openrouter:" + model_name] = (
                lambda model_name=model_name: openrouter_text(
                    prompt, max_tokens=650, temperature=0.2, image=image,
                    model_name=model_name
                )
            )

    if not jobs:
        raise RuntimeError("No backup vision providers are configured")

    executor = ThreadPoolExecutor(max_workers=len(jobs))
    futures = {executor.submit(fn): name for name, fn in jobs.items()}
    errors = []
    try:
        pending = set(futures)
        while pending:
            done, pending = wait(pending, timeout=18, return_when=FIRST_COMPLETED)
            if not done:
                break
            for future in done:
                name = futures[future]
                try:
                    parsed = _parse_json_response(future.result())
                    if not isinstance(parsed, dict):
                        raise ValueError("Response was not a JSON object")
                    parsed["_engine"] = name
                    print("Backup race winner:", name)
                    return parsed
                except Exception as exc:
                    errors.append(f"{name}: {type(exc).__name__}: {str(exc)[:160]}")
                    print("Backup provider failed:", name, type(exc).__name__, str(exc)[:200])
        raise RuntimeError("All parallel backup providers failed: " + "; ".join(errors))
    finally:
        # Do not hold the API response open for slower losing requests.
        for future in futures:
            if not future.done():
                future.cancel()
        executor.shutdown(wait=False, cancel_futures=True)


MAX_IMAGE_BYTES = 12 * 1024 * 1024
IMAGE_SIZE = (224, 224)

app = FastAPI(
    title="Growora AI",
    description="Plant health analysis and care assistant",
    version="2.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


print("Loading LeafLensAI classifier...")
# onnxruntime uses a fraction of TensorFlow's memory, so this fits Render's free 512 MB plan.
_options = ort.SessionOptions()
_options.intra_op_num_threads = 1
model = ort.InferenceSession(str(MODEL_PATH), sess_options=_options, providers=["CPUExecutionProvider"])

with open(CLASS_MAP_PATH, "r") as f:
    class_indices = json.load(f)

index_to_class = {int(v): k for k, v in class_indices.items()}

gemini_client = (
    genai.Client(api_key=GEMINI_API_KEY)
    if GEMINI_API_KEY else None
)

print("Classifier loaded:", len(index_to_class), "classes")
print("Gemini configured:", gemini_client is not None)
print("Gemini model:", GEMINI_MODEL)


# --------------------------------------------------
# IMAGE PROCESSING
# --------------------------------------------------

def prepare_image(image_bytes):
    try:
        image = Image.open(io.BytesIO(image_bytes))
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)

        # Gemini receives a clean JPEG version of the original image.
        gemini_buffer = io.BytesIO()
        gemini_copy = image.copy()
        gemini_copy.thumbnail((768, 768), Image.Resampling.LANCZOS)
        gemini_copy.save(gemini_buffer, format="JPEG", quality=80)

        # The classifier has MobileNetV2 preprocessing INSIDE its graph.
        # Therefore, supply raw RGB pixel values from 0 to 255 here.
        resized = image.resize(IMAGE_SIZE, Image.Resampling.LANCZOS)
        array = np.asarray(resized, dtype=np.float32)
        array = np.expand_dims(array, axis=0)

        return array, gemini_buffer.getvalue()

    except Exception as e:
        raise ValueError(f"Could not process image: {e}")


# --------------------------------------------------
# LEAFLENS VISION: OUR TRAINED MODEL
# --------------------------------------------------

def run_classifier(image_array):
    probabilities = model.run(None, {"image": image_array})[0][0]
    top_indices = np.argsort(probabilities)[::-1][:5]

    results = [
        {
            "class": index_to_class[int(i)],
            "confidence": round(float(probabilities[i]) * 100, 2)
        }
        for i in top_indices
    ]

    return {
        "prediction": results[0],
        "top_5": results
    }


# --------------------------------------------------
# GEMINI UTILITIES
# --------------------------------------------------

def generate_json(contents):
    engine = GEMINI_MODEL
    has_backup = bool(GROQ_API_KEY or OPENROUTER_API_KEY)
    prompt, image_part = contents
    image = image_part.inline_data.data

    if gemini_client is not None:
        try:
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
                max_output_tokens=2048,
                thinking_config=types.ThinkingConfig(
                    thinking_level=types.ThinkingLevel.MINIMAL
                ),
                http_options=types.HttpOptions(timeout=10000) if has_backup else None,
            )
            response = gemini_client.models.generate_content(
                model=GEMINI_MODEL, contents=contents, config=config
            )
            parsed = _parse_json_response((response.text or "").strip())
            if not isinstance(parsed, dict):
                raise ValueError("Gemini response was not a JSON object")
            parsed["_engine"] = GEMINI_MODEL
            print("Gemini success:", GEMINI_MODEL)
            return parsed
        except Exception as exc:
            print("Gemini priority attempt failed; starting parallel backup race:",
                  type(exc).__name__, str(exc)[:200])
    elif not has_backup:
        raise RuntimeError("No vision provider is configured")

    if has_backup:
        return _race_backup_models(prompt, image)
    raise RuntimeError("Gemini failed and no backup providers are configured")


# --------------------------------------------------
# GEMINI VISION: INDEPENDENT IMAGE ANALYSIS
# --------------------------------------------------



_discovered_models = []


def available_gemini_models():
    """Flash models (version 3+) this API key can list, newest first. Cached."""
    if not _discovered_models:
        try:
            found = []
            for m in gemini_client.models.list():
                name = (m.name or "").split("/")[-1]
                match = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?", name)
                if match and float(match.group(1)) >= 3 and "generateContent" in (m.supported_actions or []):
                    found.append((float(match.group(1)), name))
            _discovered_models.extend(name for _, name in sorted(found, reverse=True))
        except Exception as exc:
            print("Could not list Gemini models:", type(exc).__name__, str(exc)[:200])
    return _discovered_models


def gemini_generate_with_fallback(*args, **kwargs):
    if gemini_client is None:
        raise RuntimeError("Gemini is not configured")

    original_model = kwargs.pop("model", GEMINI_MODEL)
    candidates = list(dict.fromkeys([
        original_model,
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.6-flash",
        *available_gemini_models()
    ]))

    errors = []
    # Two passes: a busy model (503/429) often recovers within seconds.
    for attempt, model_name in [(a, m) for a in range(2) for m in candidates]:
        if attempt == 1 and model_name == candidates[0]:
            time.sleep(2)
        try:
            response = gemini_client.models.generate_content(
                *args, model=model_name, **kwargs
            )
            if not getattr(response, "text", None) or not response.text.strip():
                raise RuntimeError("Gemini returned an empty response")

            print(f"Gemini success: {model_name}")
            return response
        except Exception as exc:
            errors.append(f"{model_name}:{type(exc).__name__}")
            print(f"Gemini model failed: {model_name} ({type(exc).__name__}): {str(exc)[:300]}")

    raise RuntimeError("Gemini models failed: " + ", ".join(errors))


def analyze_with_gemini(image_bytes, plant_name="", symptoms=""):
    """Single fast Gemini call that returns the complete, user-ready report."""
    image_part = types.Part.from_bytes(data=image_bytes, mime_type="image/jpeg")

    prompt = f"""
You are Growora AI, an expert plant pathologist and friendly gardening coach.
Look carefully at the attached photo and give the person a clear, useful answer.

User hints (may be empty, never trust them over the photo):
Plant name: {plant_name or "not given"}
Symptoms noticed: {symptoms or "not given"}

Rules:
- Base everything on what is actually visible. Never invent symptoms.
- If the photo is not a plant, set is_plant_image to false.
- Identify the plant by common name (scientific name in brackets) only when you can support it.
- Rank at most 3 likely conditions, most likely first. Never list more than 3.
- Speak plainly to a home gardener. No technical jargon, no mention of AI models, classifiers or verification.
- Never claim a lab-confirmed diagnosis. Be honest when unsure.
- No pesticide brands or dosages. You may say a local garden centre can suggest a labelled treatment.
- If the plant looks healthy, say so and give simple care tips.
- If the photo is unclear, still give safe general advice and one specific photo tip.
- Be concise: summary max 2 sentences, each step max 2 sentences.

Return ONLY valid JSON, exactly this shape:
{{
  "is_plant_image": true,
  "plant": "Pear tree (Pyrus)",
  "plant_confidence": "low, moderate or high",
  "health": "healthy, issue_detected or unclear",
  "headline": "short plain title, e.g. Pear trellis rust",
  "summary": "1-2 friendly sentences on what you see and what it means",
  "confidence": "low, moderate or high",
  "conditions": [
    {{"name": "string", "likelihood": "high, moderate or low", "why": "one short sentence of visible evidence"}}
  ],
  "what_to_do": [
    {{"title": "short action", "details": "1-2 sentences", "priority": "high, medium or low"}}
  ],
  "avoid": ["max 2 short items"],
  "prevention": ["max 3 short items"],
  "watch_for": ["max 2 short items"],
  "see_expert": "one sentence, or empty string if not needed",
  "photo_tip": "one sentence if the photo limits accuracy, else empty string"
}}
Limits: conditions max 3, what_to_do max 4.
"""
    return generate_json([prompt, image_part])


def build_report(g, classifier_result):
    """Turn Gemini's answer into the report structure used by the app."""
    g = g if isinstance(g, dict) else {}
    conditions = [c for c in (g.get("conditions") or []) if isinstance(c, dict)][:3]
    steps = [x for x in (g.get("what_to_do") or []) if isinstance(x, dict)][:4]
    confidence = str(g.get("confidence") or "low").lower()
    health = str(g.get("health") or "unclear").lower()
    is_plant = g.get("is_plant_image") is not False

    if not is_plant:
        status = "not_a_plant"
    elif confidence == "low" or health == "unclear":
        status = "inconclusive"
    else:
        status = "verified"

    # The classifier only breaks ties when Gemini is unsure.
    top = (classifier_result or {}).get("prediction") or {}
    if status == "inconclusive" and is_plant and top.get("confidence", 0) >= 90:
        label = str(top.get("class", "")).replace("_", " ")
        if label and not any(label.lower() in str(c.get("name", "")).lower() for c in conditions):
            conditions = (conditions + [{
                "name": label, "likelihood": "low",
                "why": "A possible match, but the photo is not clear enough to be sure."
            }])[:3]

    if health == "healthy":
        issue = "Looks healthy"
    else:
        issue = g.get("headline") or (conditions[0].get("name") if conditions else "")

    report = {
        "verification_status": status,
        "agreement_status": "agree" if status == "verified" else "inconclusive",
        "verified_disease": issue if status == "verified" else "",
        "likely_issue": issue,
        "verification_reason": g.get("summary", ""),
        "report_summary": g.get("summary", ""),
        "overall_confidence": confidence,
        "health": health,
        "plant": g.get("plant", ""),
        "conditions": conditions,
        "supporting_evidence": [c.get("why") for c in conditions if c.get("why")],
        "uncertainties": [g["photo_tip"]] if g.get("photo_tip") else [],
        "recommended_actions": [
            {"step": i + 1, "title": x.get("title", ""), "details": x.get("details", ""),
             "priority": x.get("priority", "medium")}
            for i, x in enumerate(steps)
        ],
        "avoid_for_now": (g.get("avoid") or [])[:2],
        "prevention_tips": (g.get("prevention") or [])[:3],
        "monitoring_plan": (g.get("watch_for") or [])[:2],
        "when_to_seek_expert": g.get("see_expert", ""),
        "photo_tip": g.get("photo_tip", ""),
        "medical_or_agricultural_disclaimer": "AI-assisted guidance, not a confirmed diagnosis.",
    }
    if status == "not_a_plant":
        report.update({"likely_issue": "No plant found in this photo", "recommended_actions": [],
                       "prevention_tips": [], "monitoring_plan": [], "avoid_for_now": []})

    vision = {
        "is_plant_image": is_plant,
        "plant_identification": g.get("plant", ""),
        "identification_confidence": g.get("plant_confidence", ""),
        "visible_symptoms": [c.get("why") for c in conditions if c.get("why")],
        "possible_conditions": [
            {"name": c.get("name"), "likelihood": c.get("likelihood"), "visual_evidence": c.get("why")}
            for c in conditions
        ],
        "visual_analysis_summary": g.get("summary", ""),
    }
    return report, vision


# --------------------------------------------------
# API ENDPOINTS
# --------------------------------------------------

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return {
        "project": "Growora AI",
        "status": "online",
        "version": "2.0.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "classifier_loaded": model is not None,
        "classes": len(index_to_class),
        "gemini_configured": gemini_client is not None,
        "openrouter_configured": bool(OPENROUTER_API_KEY),
        "openrouter_model": OPENROUTER_MODEL,
        "groq_configured": bool(GROQ_API_KEY),
        "groq_model": GROQ_MODEL,
        
        "gemini_model": GEMINI_MODEL
    }


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Upload an image.")

    contents = await file.read(MAX_IMAGE_BYTES + 1)

    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be under 12 MB.")

    try:
        image_array, _ = prepare_image(contents)
        result = await run_in_threadpool(run_classifier, image_array)

        return {
            "success": True,
            **result
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    plant_name: str = Form(default=""),
    symptoms: str = Form(default="")
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Upload an image.")

    contents = await file.read(MAX_IMAGE_BYTES + 1)
    if len(contents) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="Image must be under 12 MB.")

    try:
        image_array, gemini_image = prepare_image(contents)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    async def vision():
        if gemini_client is None and not (GROQ_API_KEY or OPENROUTER_API_KEY):
            return None
        try:
            return await asyncio.wait_for(
                run_in_threadpool(analyze_with_gemini, gemini_image, plant_name, symptoms),
                timeout=45
            )
        except Exception as e:
            print("Gemini analysis unavailable:", type(e).__name__, str(e)[:300])
            return None

    # Classifier and Gemini run at the same time for speed.
    classifier_result, gemini_result = await asyncio.gather(
        run_in_threadpool(run_classifier, image_array),
        vision()
    )

    if not gemini_result:
        return {
            "success": True,
            "analysis_complete": False,
            "verification_status": "classifier_only",
            "classifier": classifier_result,
            "gemini_analysis": None,
            "combined_report": None
        }

    report, vision_summary = build_report(gemini_result, classifier_result)
    return {
        "success": True,
        "analysis_complete": True,
        "verification_status": report["verification_status"],
        "classifier": classifier_result,
        "gemini_analysis": vision_summary,
        "combined_report": report,
        "engines": {"vision_ai": gemini_result.get("_engine", GEMINI_MODEL)}
    }


# --------------------------------------------------
# PLANT BUDDY: CONTEXT-AWARE GEMINI CHAT
# --------------------------------------------------

from pydantic import BaseModel, Field


class LeafLensChatRequest(BaseModel):
    message: str
    history: list[dict] = Field(default_factory=list)
    report: dict | None = None


def generate_plant_buddy_reply(payload: LeafLensChatRequest):
    report_context = json.dumps(
        payload.report or {},
        ensure_ascii=False
    )[:10000]

    history_context = json.dumps(
        payload.history[-8:],
        ensure_ascii=False
    )[:8000]

    prompt = f"""
You are Plant Buddy, the friendly and knowledgeable plant-care
assistant inside Growora AI.

PERSONALITY:
Warm, clever, encouraging, easy to understand, and conversational.
You can be playful, but never careless with plant-health advice.

CURRENT PLANT REPORT:
{report_context}

RECENT CONVERSATION:
{history_context}

USER QUESTION:
{payload.message}

GUIDELINES:
- Use the attached plant report as context when available.
- If the report verification_status is not "verified", treat classifier_prediction only as an unverified model guess. Do not describe it as a diagnosis and do not provide disease-specific treatment. Give safe general observation steps and ask for a clearer photo or confirmed plant name.
- If the report verification_status is "verified", use verified_report as the primary scan context and explain its limits without overstating certainty.
- Explain plant science in accessible language.
- Clearly distinguish observation, possibility, and confirmed fact.
- Ask useful follow-up questions when the plant species, symptoms,
  watering, light, soil or climate context is missing.
- Do not invent a diagnosis.
- Never claim that an image proves a pathogen.
- Do not recommend pesticide dosages or chemical mixtures.
- Prefer safe, practical care guidance.
- For serious or uncertain disease cases, recommend a local
  agricultural extension expert or qualified plant specialist.
- Do not pretend to have seen a new image unless one was supplied.
- Never claim that you have stored a plant or reminder unless
  an actual storage action has been performed.
- Keep responses helpful and reasonably concise.

Respond naturally in plain text.
"""

    response = gemini_generate_with_fallback(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.45,
            max_output_tokens=900,
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL
            )
        )
    )

    if not response.text:
        raise RuntimeError("Plant Buddy returned an empty response.")

    return response.text.strip()




@app.post("/chat")
async def plant_buddy(payload: LeafLensChatRequest):
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    prompt = f"""You are Plant Buddy in Growora AI.
Give friendly, accurate, concise plant-care advice.
Do not invent diagnoses or claim to have seen an image not provided.

Plant report:
{json.dumps(payload.report or {}, ensure_ascii=False)[:8000]}

Recent conversation:
{json.dumps(payload.history[-6:], ensure_ascii=False)[:5000]}

User: {payload.message}

RESPONSE STYLE:
- Answer the exact question immediately.
- Keep replies around 50-90 words. Use fewer when possible.
- Use simple, natural, conversational language.
- Never use Markdown bold, asterisks, headings or long introductions.
- Avoid repeating information or asking unnecessary questions.
- Give only the most useful practical actions.
- Use short numbered steps only when instructions require them.
- Ask at most one follow-up question, only when essential.
- Do not invent plant diagnoses or unsafe treatments.
"""


    reply, engine = None, None

    # Groq is the first chat route because this is a short text-only request.
    # Keep the completion budget below the observed 1,000 OTPM ceiling.
    if GROQ_API_KEY:
        try:
            reply = await run_in_threadpool(groq_text, prompt, max_tokens=450, temperature=0.25)
            engine = "groq:" + GROQ_MODEL
        except Exception as e:
            print("Plant Buddy Groq FAILED:", type(e).__name__, str(e)[:240])

    if not reply and gemini_client is not None:
        try:
            reply = await run_in_threadpool(generate_plant_buddy_reply, payload)
            engine = "gemini:" + GEMINI_MODEL
        except Exception as e:
            print("Plant Buddy Gemini FAILED:", type(e).__name__, str(e)[:240])

    if not reply and OPENROUTER_API_KEY and _usable_openrouter_models():
        try:
            reply = await run_in_threadpool(
                openrouter_text, prompt, max_tokens=450, temperature=0.25
            )
            engine = "openrouter"
        except Exception as e:
            print("Plant Buddy OpenRouter FAILED:", type(e).__name__, str(e)[:240])

    if not reply:
        raise HTTPException(status_code=502, detail="Plant Buddy is temporarily unavailable. Please try again.")

    print("Plant Buddy SUCCESS:", engine)
    return {"success": True, "reply": reply, "assistant": "Growora AI Plant Buddy"}


@app.get("/test-gemini")
async def test_gemini():
    if gemini_client is None:
        return {"success": False, "error": "Gemini client not configured"}

    try:
        response = await run_in_threadpool(
            gemini_client.models.generate_content,
            model=GEMINI_MODEL,
            contents="Reply exactly: GEMINI WORKS"
        )
        return {
            "success": bool(response.text and response.text.strip()),
            "model": GEMINI_MODEL,
            "reply": response.text
        }
    except Exception as e:
        print("Gemini diagnostic failed:", type(e).__name__, str(e))
        return {
            "success": False,
            "model": GEMINI_MODEL,
            "error": type(e).__name__,
            "detail": str(e)[:500]
        }
