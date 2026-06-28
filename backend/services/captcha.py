"""图片验证码生成与校验服务，内存存储 + 自动过期。"""

import base64
import io
import random
import string
import time
import uuid

from PIL import Image, ImageDraw, ImageFont

# 验证码存储：{captcha_id: (text, expire_timestamp)}
_captcha_store: dict[str, tuple[str, float]] = {}

# 验证码有效期（秒）
CAPTCHA_EXPIRE_SECONDS = 300  # 5 分钟

# 验证码字符集（排除易混淆字符）
CAPTCHA_CHARS = string.ascii_uppercase + string.digits
CAPTCHA_CHARS = CAPTCHA_CHARS.replace("0", "").replace("O", "").replace("I", "").replace("1", "").replace("l", "")


def _cleanup_expired() -> None:
    """清理已过期的验证码。"""
    now = time.time()
    expired_keys = [k for k, (_, exp) in _captcha_store.items() if exp < now]
    for k in expired_keys:
        del _captcha_store[k]


def generate_captcha() -> tuple[str, str]:
    """生成图片验证码。

    Returns:
        (captcha_id, base64_image) 元组：
        - captcha_id: 验证码唯一标识，用于后续校验
        - base64_image: Base64 编码的 PNG 图片，可直接用于 data URI
    """
    _cleanup_expired()

    # 生成 4 位随机验证码文本
    text = "".join(random.choices(CAPTCHA_CHARS, k=4))
    captcha_id = str(uuid.uuid4())

    # 存入内存，设置过期时间
    _captcha_store[captcha_id] = (text, time.time() + CAPTCHA_EXPIRE_SECONDS)

    # 生成验证码图片
    image = _render_captcha_image(text)
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    image_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")

    return captcha_id, f"data:image/png;base64,{image_base64}"


def _render_captcha_image(text: str) -> Image.Image:
    """渲染验证码图片，带干扰线和噪点。

    Args:
        text: 验证码文本。

    Returns:
        PIL Image 对象。
    """
    width, height = 160, 60
    image = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(image)

    # 尝试加载字体，失败则用默认
    try:
        font = ImageFont.truetype("arial.ttf", 36)
    except (OSError, IOError):
        font = ImageFont.load_default()

    # 绘制验证码字符（每个字符有随机偏移和旋转效果通过位置模拟）
    char_width = width // (len(text) + 1)
    for i, char in enumerate(text):
        x = char_width * (i + 1) - 20 + random.randint(-5, 5)
        y = random.randint(5, 15)
        # 随机颜色
        color = (random.randint(0, 100), random.randint(0, 100), random.randint(100, 200))
        draw.text((x, y), char, fill=color, font=font)

    # 绘制干扰线
    for _ in range(4):
        x1 = random.randint(0, width)
        y1 = random.randint(0, height)
        x2 = random.randint(0, width)
        y2 = random.randint(0, height)
        line_color = (random.randint(100, 200), random.randint(100, 200), random.randint(100, 200))
        draw.line([(x1, y1), (x2, y2)], fill=line_color, width=1)

    # 绘制噪点
    for _ in range(100):
        x = random.randint(0, width - 1)
        y = random.randint(0, height - 1)
        pixel_color = (random.randint(150, 255), random.randint(150, 255), random.randint(150, 255))
        image.putpixel((x, y), pixel_color)

    return image


def verify_captcha(captcha_id: str, text: str) -> bool:
    """校验验证码，校验后立即删除（一次性使用）。

    Args:
        captcha_id: 验证码唯一标识。
        text: 用户输入的验证码文本。

    Returns:
        校验成功返回 True，失败返回 False。
    """
    _cleanup_expired()

    stored = _captcha_store.pop(captcha_id, None)
    if stored is None:
        return False

    stored_text, _ = stored
    # 大小写不敏感比较
    return stored_text.upper() == text.strip().upper()
