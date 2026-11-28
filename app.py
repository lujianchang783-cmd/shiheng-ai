"""食衡 AI - lightweight FastAPI backend for meal-photo analysis and assistant."""
from __future__ import annotations

import asyncio
import base64
import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
MAX_IMAGE_BYTES = 9 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

app = FastAPI(title="食衡 AI 营养助手", version="0.2.0")
logger = logging.getLogger("shiheng")
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMITS = {"/api/chat": (12, 60), "/api/analyze": (5, 60)}

@app.middleware("http")
async def protect_api(request: Request, call_next):
    limit = _RATE_LIMITS.get(request.url.path)
    if limit:
        # Render forwards the client address through X-Forwarded-For.
        # Use the first address only as a best-effort per-IP throttle; this is
        # process-local and should be replaced by shared storage for multi-instance deployments.
        forwarded = request.headers.get("x-forwarded-for", "")
        ip = forwarded.split(",", 1)[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        now = time.monotonic(); bucket = _RATE_BUCKETS[ip]
        window = limit[1]
        while bucket and now - bucket[0] > window:
            bucket.popleft()
        if len(bucket) >= limit[0]:
            return JSONResponse(status_code=429, content={"detail": "请求过于频繁，请稍后再试。"}, headers={"Retry-After": str(window)})
        bucket.append(now)
    return await call_next(request)


def get_client():def compress_chat_image(data_url):
    """压缩聊天图片，减少发送给 AI 的数据量"""
    header, encoded = data_url.split(",", 1)
    image_bytes = base64.b64decode(encoded)

    with Image.open(io.BytesIO(image_bytes)) as img:
        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((1024, 1024))

        output = io.BytesIO()
        img.save(
            output,
            format="JPEG",
            quality=78,
            optimize=True
        )

    compressed = base64.b64encode(output.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{compressed}"
    api_key = os.getenv("ARK_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError as exc:  # pragma: no cover - setup hint
        raise HTTPException(status_code=500, detail="后端缺少 openai 依赖，请先安装 requirements.txt") from exc
    return OpenAI(
    api_key=api_key,
    base_url=os.getenv(
        "ARK_BASE_URL",
        "https://ark.cn-beijing.volces.com/api/v3"
    ).strip(),
    timeout=90.0,
    max_retries=1,
    )


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    context: dict[str, Any] = Field(default_factory=dict)
    history: list[dict[str, str]] = Field(default_factory=list)
    image_data_url: str | None = Field(default=None, max_length=18_000_000)


FOOD_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string"},
                    "grams": {"type": "number"},
                    "kcal_per_100g": {"type": "number"},
                    "protein_per_100g": {"type": "number"},
                    "fat_per_100g": {"type": "number"},
                    "carb_per_100g": {"type": "number"},
                    "confidence": {"type": "number"},
                    "note": {"type": "string"},
                },
                "required": ["name", "grams", "kcal_per_100g", "protein_per_100g", "fat_per_100g", "carb_per_100g", "confidence", "note"],
            },
        },
        "overall_note": {"type": "string"},
    },
    "required": ["items", "overall_note"],
}

CHAT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "reply": {"type": "string"},
        "action": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "type": {"type": "string", "enum": ["none", "add_item", "update_item", "delete_item"]},
                "target_name": {"type": "string"},
                "new_name": {"type": "string"},
                "grams": {"type": ["number", "null"]},
                "kcal": {"type": ["number", "null"]},
                "protein": {"type": ["number", "null"]},
                "fat": {"type": ["number", "null"]},
                "carbs": {"type": ["number", "null"]},
            },
            "required": ["type", "target_name", "new_name", "grams", "kcal", "protein", "fat", "carbs"],
        },
    },
    "required": ["reply", "action"],
}


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "ai_configured": bool(os.getenv("ARK_API_KEY", "").strip()),
        "vision_model": os.getenv("ARK_MODEL", "doubao-seed-2-1-lite"),
        "chat_model": os.getenv("ARK_MODEL", "doubao-seed-2-1-lite"),
    }


@app.post("/api/analyze")
async def analyze_food(image: UploadFile = File(...), meal_note: str = Form(default="")):
    if image.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="仅支持 JPG、PNG 或 WEBP 图片")
    raw = await image.read(MAX_IMAGE_BYTES + 1)
    if not raw:
        raise HTTPException(status_code=400, detail="图片内容为空")
    if len(raw) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=413, detail="图片不能超过 12 MB")
    # Verify actual file signatures rather than trusting the browser MIME header.
    valid = ((image.content_type == "image/jpeg" and raw.startswith(b"\xff\xd8\xff")) or
             (image.content_type == "image/png" and raw.startswith(b"\x89PNG\r\n\x1a\n")) or
             (image.content_type == "image/webp" and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"))
    if not valid:
        raise HTTPException(status_code=415, detail="图片内容与文件格式不匹配，请转换为 JPG、PNG 或 WEBP")

    client = get_client()
    if client is None:
        raise HTTPException(status_code=503, detail="尚未配置 ARK_API_KEY。请在 Render 环境变量中配置火山方舟 API Key。")

    encoded = base64.b64encode(raw).decode("utf-8")
    image_url = f"data:{image.content_type};base64,{encoded}"
    prompt = (
        "你是营养记录应用中的食物识别模块。请分析用户餐盘照片，输出每一种可辨认食物。"
        "必须区分可见食物与不确定猜测；无法判断时给出低置信度并在 note 说明。"
        "grams 是按图片估算的可食部分重量，绝不能声称是精确称重；若缺乏尺度信息，保守估算并在 note 说明。"
        "营养字段是该食物每100克的估计值，不是当前份量总值。对复合菜按常见做法估算，并明确烹饪方式不确定性。"
        "confidence 范围0到1。不要添加照片中看不到的食物。整体说明写明份量估计限制。"
    )
    if meal_note.strip():
        prompt += f"\n用户补充说明：{meal_note.strip()[:500]}"

    try:
        started = time.monotonic()
        response = await asyncio.to_thread(
            client.responses.create,
            model=os.getenv("ARK_MODEL", "doubao-seed-2-1-lite"),
            input=[{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": prompt},
                    chat_image_data_url = compress_chat_image(req.image_data_url)

user_content = [
    {"type": "input_image", "image_url": chat_image_data_url, "detail": "low"},
]
                ],
            }],
            text={"format": {"type": "json_schema", "name": "meal_analysis", "strict": True, "schema": FOOD_SCHEMA}},
        )
        logger.info("meal analysis model_call_ms=%d image_bytes=%d", int((time.monotonic()-started)*1000), len(raw))
        import json
        result = json.loads(response.output_text)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("meal analysis failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="识别服务暂时不可用，请稍后重试；服务器已记录错误类型。") from exc

    cleaned = []
    for item in result.get("items", []):
        grams = max(1, min(float(item["grams"]), 2000))
        confidence = max(0, min(float(item["confidence"]), 1))
        cleaned.append({
            "name": str(item["name"])[:60],
            "grams": round(grams, 1),
            "kcal_per_100g": max(0, min(float(item["kcal_per_100g"]), 1000)),
            "protein_per_100g": max(0, min(float(item["protein_per_100g"]), 100)),
            "fat_per_100g": max(0, min(float(item["fat_per_100g"]), 100)),
            "carb_per_100g": max(0, min(float(item["carb_per_100g"]), 100)),
            "confidence": round(confidence, 2),
            "note": str(item["note"])[:180],
        })
    return {"items": cleaned, "overall_note": str(result.get("overall_note", "请核对食物与份量"))[:500]}


@app.post("/api/chat")
def assistant_chat(req: ChatRequest):
    client = get_client()
    if client is None:
        raise HTTPException(status_code=503, detail="尚未配置 ARK_API_KEY。请在 Render 环境变量中配置火山方舟 API Key。")

    system = (
        "你是中文营养记录应用‘食衡 AI’的饮食助手。用清晰、谨慎、友善的中文回答。"
        "只根据传入的 profile、today_summary、meals 等上下文回答个性化摄入问题；没有的数据要说明。"
        "不要诊断疾病，不要承诺减重结果，不建议极端节食。提醒照片估量和营养估算存在误差。"
        "如果用户要求对当前饮食记录进行新增、修改或删除，必须在 action 中提出待确认操作，绝不声称已经改好。"
        "更新时优先精确匹配 target_name；用户给了克数时填 grams；用户指定热量或宏量营养素时填对应字段。"
        "若不涉及记录变更，action.type 使用 none。add_item 时应根据用户明确提供的数据填写；没有的数据留 null。"
        "action 中的 kcal/protein/fat/carbs 均表示该份食物的总量，不是每100克数值。"
    )
    messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for entry in req.history[-10:]:
        role = entry.get("role")
        content = entry.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            messages.append({"role": role, "content": content[:2000]})
    context_text = "当前应用数据(JSON)：" + __import__("json").dumps(req.context, ensure_ascii=False)[:12000]
    user_content: Any = context_text + "\n\n用户问题：" + req.message
        if req.image_data_url:
        if not req.image_data_url.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
            raise HTTPException(status_code=415, detail="助手图片仅支持 JPG、PNG 或 WEBP")

        chat_image_data_url = compress_chat_image(req.image_data_url)

        logger.info(
            "chat image size: %d -> %d chars",
            len(req.image_data_url),
            len(chat_image_data_url)
        )

        user_content = [
            {"type": "input_text", "text": user_content + "\n请结合附图分析餐食；若需要记入饮食日志，请提出待确认操作。"},
            {"type": "input_image", "image_url": chat_image_data_url, "detail": "low"},
        ]
        ]
    messages.append({"role": "user", "content": user_content})

    try:
        started = time.monotonic()
        response = client.responses.create(
            model=os.getenv("ARK_MODEL", "doubao-seed-2-1-lite"),
            input=messages,
            text={"format": {"type": "json_schema", "name": "nutrition_assistant", "strict": True, "schema": CHAT_SCHEMA}},
        )
        logger.info("chat model_call_ms=%d", int((time.monotonic()-started)*1000))
        import json
        payload = json.loads(response.output_text)
    except Exception as exc:
        logger.exception("chat failed: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="AI 助手暂时不可用，请稍后重试；服务器已记录错误类型。") from exc
    return payload


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "index.html")


@app.get("/manifest.json")
def manifest():
    return FileResponse(BASE_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(BASE_DIR / "sw.js", media_type="application/javascript")


@app.get("/icon.svg")
def icon():
    return FileResponse(BASE_DIR / "icon.svg", media_type="image/svg+xml")


# Keep static assets available if the project is extended later.
app.mount("/static", StaticFiles(directory=BASE_DIR), name="static")
