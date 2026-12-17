from fastapi.middleware.cors import CORSMiddleware
import asyncio
import time
import urllib.error
import urllib.request
import io
import os
import json
import re
from pathlib import Path

import numpy as np
import tensorflow as tf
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

MODEL_PATH = ROOT / "models/mobilenetv2_v3_finetune/best_model.keras"
CLASS_MAP_PATH = ROOT / "models/mobilenetv2_v3/class_indices.json"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")
OPENROUTER_FALLBACK_MODELS = [
    m.strip() for m in os.getenv("OPENROUTER_FALLBACK_MODELS", "openrouter/free").split(",") if m.strip()
]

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


def openrouter_text(prompt, max_tokens=700, temperature=0.3):
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is missing")
    models = [m.strip() for m in (OPENROUTER_MODEL or "").split(",") if m.strip()]
    models += [m for m in OPENROUTER_FALLBACK_MODELS if m not in models]
    if not models:
        raise RuntimeError("No OpenRouter model configured")
    last_error = None
    for model_name in models:
        payload = {
            "model": model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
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
                "X-Title": "LeafLensAI",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            text = _extract_openrouter_text(result)
            print("OpenRouter success:", model_name)
            return text
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:400]
            print("OpenRouter HTTP", e.code, "on", model_name, body)
            last_error = RuntimeError("HTTP %s on %s" % (e.code, model_name))
        except Exception as e:
            print("OpenRouter failed on", model_name, type(e).__name__, e)
            last_error = e
    raise RuntimeError("All OpenRouter models failed: %s" % last_error)


MAX_IMAGE_BYTES = 12 * 1024 * 1024
IMAGE_SIZE = (224, 224)

app = FastAPI(
    title="LeafLensAI",
    description="Dual-AI plant health analysis and care assistant",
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
model = tf.keras.models.load_model(MODEL_PATH)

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
        image.save(gemini_buffer, format="JPEG", quality=90)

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
    probabilities = model.predict(image_array, verbose=0)[0]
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
    if gemini_client is None:
        raise RuntimeError("Gemini API key is not configured.")

    response = gemini_generate_with_fallback(
        model=GEMINI_MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=4096,
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.MINIMAL
            )
        )
    )

    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")

    text = response.text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        first, last = text.find("{"), text.rfind("}")
        if first != -1 and last > first:
            return json.loads(text[first:last + 1])
        raise


# --------------------------------------------------
# GEMINI VISION: INDEPENDENT IMAGE ANALYSIS
# --------------------------------------------------



def gemini_generate_with_fallback(*args, **kwargs):
    if gemini_client is None:
        raise RuntimeError("Gemini is not configured")

    original_model = kwargs.pop("model", GEMINI_MODEL)
    candidates = list(dict.fromkeys([
        original_model,
        "gemini-3.1-flash-lite"
    ]))

    errors = []
    for model_name in candidates:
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
    image_part = types.Part.from_bytes(
        data=image_bytes,
        mime_type="image/jpeg"
    )

    prompt = f"""
You are the independent botanical vision specialist for LeafLensAI.

Analyze the attached plant image independently.
Do NOT assume the plant species or disease.

Optional information supplied by the user:
Plant name: {plant_name or "Not provided"}
User-observed symptoms: {symptoms or "Not provided"}

Examine:
1. Whether the image actually shows a plant leaf.
2. Identify the plant species or crop from visible evidence, only when supportable.
3. Inspect the whole uploaded image and determine whether it actually shows a leaf/plant.
4. Visible symptoms such as spots, curling, yellowing, lesions,
   discoloration, holes, wilting or unusual growth.
5. Whether the visible plant and symptoms are consistent with a likely disease.
6. Alternative explanations, including environmental stress,
   pests, nutritional issues, disease or image-quality limitations.

Important:
- Do not invent symptoms that are not visible.
- Do not claim a specific pathogen is confirmed from appearance alone.
- Clearly distinguish visible observations from possible explanations.
- If the image is unclear or the plant cannot be identified, say so.
- If the image is a person, animal, food, drawing, screenshot or unrelated object, set is_plant_image to false.
- Use the uploaded pixels as evidence. Never infer a plant from the user's optional text alone.
- Do not prescribe pesticides or chemical dosages.
- Be honest about uncertainty.

Return ONLY valid JSON using this structure:

{{
  "is_plant_image": true,
  "is_leaf_image": true,
  "plant_identification": "string",
  "identification_confidence": "low, moderate, or high",
  "image_quality": "string",
  "visible_symptoms": ["string"],
  "possible_conditions": [
    {{
      "name": "string",
      "likelihood": "low, moderate, or high",
      "visual_evidence": "string"
    }}
  ],
  "alternative_explanations": ["string"],
  "missing_information": ["string"],
  "visual_analysis_summary": "string"
}}
"""

    return generate_json([prompt, image_part])


# --------------------------------------------------
# INTELLIGENCE SYNTHESIZER: COMPARE BOTH AIs
# --------------------------------------------------

def synthesize_report(classifier_result, gemini_result, plant_name="", symptoms=""):
    prompt = f"""
You are LeafLensAI's plant-health intelligence synthesizer.

You have two separate assessments:
1. LeafLensAI: our independently trained plant-image classifier.
2. Independent Gemini Vision: its visual assessment of the original image.

USER CONTEXT:
Plant name: {plant_name or "Not supplied"}
User-observed symptoms: {symptoms or "Not supplied"}

LEAFLENS CLASSIFIER:
{json.dumps(classifier_result, ensure_ascii=False)}

INDEPENDENT GEMINI IMAGE ANALYSIS:
{json.dumps(gemini_result, ensure_ascii=False)}

YOUR TASK:
Act as a strict independent verifier. The uploaded image and Gemini visual assessment
must be compared against the classifier result. Do not blindly trust either model.

Before producing a disease label, explicitly check:
1. Does Gemini identify the same plant/crop family as the classifier class implies?
2. Are the visible symptoms in the photo consistent with the classifier's predicted disease?
3. Is the image actually a plant leaf, and is its quality sufficient?
4. Does Gemini's independent possible-condition list support the classifier label?

Set verification_status to:
- "verified" when the plant identity and image are sufficiently clear and the evidence is consistent.
- For a classifier label indicating a healthy plant, verification may be "verified" when the plant identity matches and no disease symptoms are visible; do not require disease symptoms for a healthy result.
- "disagreement" when plant identity or disease evidence conflicts.
- "inconclusive" when the photo is unclear, plant identity is uncertain, or evidence is insufficient.
- "not_a_plant" when the uploaded image is not a plant/leaf.

Never repeat a classifier disease label as a confirmed result when verification_status is disagreement,
inconclusive, or not_a_plant. In those cases set verified_disease to an empty string and clearly
explain that another clear photo or crop confirmation is needed.

Create useful, conservative guidance only when the evidence supports it. When uncertain,
recommend photo retake and observation, not disease-specific treatment.

SAFETY:
- Never claim a disease or pathogen is laboratory-confirmed.
- Do not equate model confidence with real-world diagnostic accuracy.
- Do not average the two models' confidence percentages.
- Do not recommend a pesticide, chemical mixture or dosage
  based only on an image.
- Prefer low-risk actions: isolate a potentially affected plant,
  inspect leaf undersides, avoid overhead watering, use clean tools,
  and monitor changes where appropriate.
- Do not tell users to remove large amounts of foliage without reason.
- Recommend a local agricultural expert when uncertainty is high,
  symptoms are severe, or the plant is valuable.
- If is_plant_image is false, set verification_status to not_a_plant and do not create a disease report. A whole-plant photo can still be a valid plant image even when an individual leaf is not isolated.
- If verification_status is disagreement or inconclusive, do not provide disease-specific treatment.
- Never invent a plant identity from the classifier label alone.

Return ONLY valid JSON:

{{
  "agreement_status": "agree, partial_agreement, disagree, or inconclusive",
  "verification_status": "verified, disagreement, inconclusive, or not_a_plant",
  "classifier_plant_match": true,
  "classifier_disease_match": true,
  "verified_disease": "string or empty string",
  "verification_reason": "short explanation grounded in visible evidence",
  "overall_confidence": "low, moderate, or high",
  "likely_issue": "string",
  "report_summary": "string",
  "supporting_evidence": ["string"],
  "uncertainties": ["string"],
  "recommended_actions": [
    {{
      "step": 1,
      "title": "string",
      "details": "string",
      "priority": "high, medium, or low"
    }}
  ],
  "avoid_for_now": ["string"],
  "prevention_tips": ["string"],
  "monitoring_plan": ["string"],
  "when_to_seek_expert": "string",
  "questions_for_user": ["string"],
  "medical_or_agricultural_disclaimer": "AI-assisted guidance, not a confirmed diagnosis."
}}
"""

    return generate_json(prompt)


# --------------------------------------------------
# API ENDPOINTS
# --------------------------------------------------

@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return {
        "project": "LeafLensAI",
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

    # Run our model first. Gemini receives the original image and
    # user context only, not the classifier output.
    classifier_result = await run_in_threadpool(
        run_classifier,
        image_array
    )

    if gemini_client is None:
        return {
            "success": True,
            "analysis_complete": False,
            "verification_status": "classifier_only",
            "classifier": classifier_result,
            "gemini_analysis": None,
            "combined_report": None
        }

    try:
        gemini_result = await asyncio.wait_for(
            run_in_threadpool(
                analyze_with_gemini,
                gemini_image,
                plant_name,
                symptoms
            ),
            timeout=60
        )
    except Exception as e:
        # Keep provider diagnostics in server logs only. Never expose API errors in the app.
        print("Independent image verification unavailable:", type(e).__name__, str(e))
        return {
            "success": True,
            "analysis_complete": False,
            "verification_status": "classifier_only",
            "classifier": classifier_result,
            "gemini_analysis": None,
            "combined_report": None
        }

    try:
        combined_report = await run_in_threadpool(
            synthesize_report,
            classifier_result,
            gemini_result,
            plant_name,
            symptoms
        )
        combined_report = combined_report if isinstance(combined_report, dict) else {}

        # Enforce the safety gate in Python as well as in the prompt.
        is_plant = gemini_result.get("is_plant_image")
        if is_plant is False:
            combined_report.update({
                "verification_status": "not_a_plant",
                "agreement_status": "disagree",
                "verified_disease": "",
                "likely_issue": "No plant leaf could be confirmed in this photo",
                "verification_reason": "The independent photo review did not confirm a plant leaf in the uploaded image.",
                "recommended_actions": [],
                "prevention_tips": [],
                "monitoring_plan": []
            })
        elif (combined_report.get("classifier_plant_match") is False
              or combined_report.get("classifier_disease_match") is False):
            combined_report.update({
                "verification_status": "disagreement",
                "agreement_status": "disagree",
                "verified_disease": "",
                "recommended_actions": [],
                "prevention_tips": [],
                "monitoring_plan": []
            })
        elif combined_report.get("verification_status") != "verified":
            combined_report["verified_disease"] = ""
            combined_report["recommended_actions"] = []
            combined_report["prevention_tips"] = []
            combined_report["monitoring_plan"] = []
    except Exception as e:
        print("Synthesis error:", type(e).__name__, str(e))
        return {
            "success": True,
            "analysis_complete": False,
            "verification_status": "verification_only",
            "classifier": classifier_result,
            "gemini_analysis": gemini_result,
            "combined_report": None
        }

    return {
        "success": True,
        "analysis_complete": True,
        "verification_status": combined_report.get("verification_status", "inconclusive"),
        "classifier": classifier_result,
        "gemini_analysis": gemini_result,
        "combined_report": combined_report,
        "engines": {
            "classifier": "LeafLensAI trained plant classifier",
            "vision_ai": GEMINI_MODEL
        }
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
assistant inside LeafLensAI.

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

    prompt = f"""You are Plant Buddy in LeafLensAI.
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
    try:
        reply = await run_in_threadpool(openrouter_text, prompt, max_tokens=700, temperature=0.3)
        engine = "openrouter:" + str(OPENROUTER_MODEL)
    except Exception as e:
        print("Plant Buddy OpenRouter FAILED:", type(e).__name__, str(e))

    if not reply and gemini_client is not None:
        try:
            reply = await run_in_threadpool(generate_plant_buddy_reply, payload)
            engine = "gemini:" + GEMINI_MODEL
        except Exception as e:
            print("Plant Buddy Gemini FAILED:", type(e).__name__, str(e))

    if not reply:
        raise HTTPException(status_code=502, detail="Plant Buddy is temporarily unavailable. Please try again.")

    print("Plant Buddy SUCCESS:", engine)
    return {"success": True, "reply": reply, "assistant": "LeafLensAI Plant Buddy"}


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
