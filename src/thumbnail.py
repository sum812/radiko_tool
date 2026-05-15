"""
thumbnail.py - Tự động tạo thumbnail giống style ảnh mẫu
Style: nền tím gradient + starburst rays + date lớn ở giữa + subtitle
"""

import math
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

from PIL import Image, ImageDraw, ImageFont, ImageFilter

logger = logging.getLogger(__name__)


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convert hex color string → (R, G, B)."""
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def _lerp_color(
    c1: Tuple[int, int, int],
    c2: Tuple[int, int, int],
    t: float,
) -> Tuple[int, int, int]:
    """Linear interpolate giữa 2 màu."""
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


class ThumbnailGenerator:
    """
    Tạo thumbnail 1920x1080 giống style ảnh mẫu:
    - Nền tím gradient từ tâm ra ngoài
    - Starburst rays toả ra từ tâm
    - Ngày tháng lớn ở giữa (YYYY.MM.DD)
    - Tên chương trình bên dưới
    - Channel name góc phải trên
    - Hashtag góc phải dưới
    """

    def __init__(self, config: dict):
        th = config.get("thumbnail", {})
        self.width = th.get("width", 1920)
        self.height = th.get("height", 1080)
        self.program_name = th.get("program_name", "FUTURE")
        self.channel_name = th.get("channel_name", "チュウモリ")
        self.hashtag = th.get("hashtag", "#むかいの喋り方")
        self.bg_outer = _hex_to_rgb(th.get("bg_color_outer", "#0a0020"))
        self.bg_inner = _hex_to_rgb(th.get("bg_color_inner", "#4a0080"))
        self.ray_color = _hex_to_rgb(th.get("ray_color", "#7a10c0"))
        self.ray_count = th.get("ray_count", 40)
        self.font_path = th.get("font_path", "")

        # Output dir
        output_dir = config.get("paths", {}).get("output_dir", "./output")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------
    # Public API
    # ---------------------------------------------------------------
    def generate(
        self,
        date: datetime,
        output_path: Optional[Path] = None,
        overlay_image: Optional[Path] = None,
    ) -> Path:
        """
        Tạo thumbnail và lưu ra file.

        Args:
            date: Ngày phát sóng
            output_path: Đường dẫn output. None → tự tạo trong output_dir
            overlay_image: (Optional) Ảnh người/logo để ghép vào góc trái

        Returns:
            Path file thumbnail đã tạo
        """
        if output_path is None:
            filename = f"thumb_{date.strftime('%Y%m%d')}.jpg"
            output_path = self.output_dir / filename

        img = Image.new("RGB", (self.width, self.height), self.bg_outer)

        # 1. Radial gradient background
        self._draw_radial_gradient(img)

        # 2. Starburst rays
        self._draw_starburst(img)

        # 3. Slight vignette / blur effect
        img = self._apply_vignette(img)

        draw = ImageDraw.Draw(img)

        # 4. Date text (center, large)
        date_str = date.strftime("%Y.%m.%d")
        self._draw_date(draw, date_str)

        # 5. Program name subtitle
        self._draw_program_name(draw)

        # 6. Channel name (top right)
        self._draw_channel_name(draw)

        # 7. Hashtag (bottom right)
        self._draw_hashtag(draw)

        # 8. Optional overlay image (person photo, logo...)
        if overlay_image and Path(overlay_image).exists():
            img = self._paste_overlay(img, Path(overlay_image))

        img.save(str(output_path), "JPEG", quality=95)
        logger.info(f"Thumbnail saved: {output_path}")
        return output_path

    # ---------------------------------------------------------------
    # Drawing helpers
    # ---------------------------------------------------------------
    def _draw_radial_gradient(self, img: Image.Image) -> None:
        """Vẽ radial gradient từ tâm (sáng tím) ra ngoài (tối)."""
        draw = ImageDraw.Draw(img)
        cx, cy = self.width // 2, self.height // 2

        # Vẽ từng pixel theo vòng ellipse (dùng banded ellipses)
        steps = 120
        for i in range(steps, -1, -1):
            t = i / steps
            color = _lerp_color(self.bg_outer, self.bg_inner, 1 - t)
            rw = int(cx * (1 - t) * 1.6)
            rh = int(cy * (1 - t) * 1.6)
            if rw > 0 and rh > 0:
                bbox = [cx - rw, cy - rh, cx + rw, cy + rh]
                draw.ellipse(bbox, fill=color)

    def _draw_starburst(self, img: Image.Image) -> None:
        """Vẽ các tia sáng toả ra từ tâm (starburst effect)."""
        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)

        cx, cy = self.width // 2, self.height // 2
        max_len = math.hypot(cx, cy) * 1.1

        for i in range(self.ray_count):
            angle = (2 * math.pi * i) / self.ray_count
            # Độ rộng mỗi tia (góc)
            spread = math.pi / self.ray_count * 0.6

            # 4 điểm tạo hình thang mảnh (wedge)
            a1 = angle - spread
            a2 = angle + spread

            x1 = cx + math.cos(a1) * 30
            y1 = cy + math.sin(a1) * 30
            x2 = cx + math.cos(a2) * 30
            y2 = cy + math.sin(a2) * 30
            x3 = cx + math.cos(a2) * max_len
            y3 = cy + math.sin(a2) * max_len
            x4 = cx + math.cos(a1) * max_len
            y4 = cy + math.sin(a1) * max_len

            # Alpha fade ra ngoài
            alpha = 55 if i % 2 == 0 else 30
            ray_color_rgba = self.ray_color + (alpha,)
            draw.polygon([(x1, y1), (x2, y2), (x3, y3), (x4, y4)], fill=ray_color_rgba)

        # Blend overlay vào image
        img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"))

    def _apply_vignette(self, img: Image.Image) -> Image.Image:
        """Thêm vignette nhẹ ở 4 góc để tạo chiều sâu (tối viền, sáng tâm)."""
        # Tạo mask: trắng ở tâm, đen ở viền
        vignette = Image.new("L", img.size, 0)
        draw = ImageDraw.Draw(vignette)

        cx, cy = self.width // 2, self.height // 2
        steps = 60
        # Vẽ các ellipse từ lớn (ngoài) đến nhỏ (trong), opacity giảm dần vào trong
        for i in range(steps):
            t = i / steps               # 0.0 = viền ngoài, 1.0 = tâm
            alpha = int(130 * (1 - t) ** 1.5)   # Càng xa tâm càng tối
            rw = int(self.width * 0.5 * (1 - t * 0.6))
            rh = int(self.height * 0.5 * (1 - t * 0.6))
            if rw > 0 and rh > 0:
                draw.ellipse(
                    [cx - rw, cy - rh, cx + rw, cy + rh],
                    fill=alpha,
                )

        # Overlay: lớp tối (RGBA đen) blended qua mask
        dark_overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dark_overlay.putalpha(vignette)

        # Invert: vùng sáng mask (tâm) → transparent; tối (viền) → đen mờ
        inverted_alpha = Image.eval(vignette, lambda x: 255 - x)
        dark_overlay.putalpha(inverted_alpha)

        result = Image.alpha_composite(img.convert("RGBA"), dark_overlay)
        return result.convert("RGB")

    def _get_font(self, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
        """Load font. Thử font_path config → system fonts → default."""
        font_candidates = []

        if self.font_path and Path(self.font_path).exists():
            font_candidates.append(self.font_path)

        # Linux system fonts
        font_candidates += [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            # macOS
            "/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial Bold.ttf",
            # Windows
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ]

        for f in font_candidates:
            if Path(f).exists():
                try:
                    return ImageFont.truetype(f, size)
                except Exception:
                    continue

        # Fallback: Pillow built-in (no TTF)
        logger.warning("No TTF font found, using Pillow default (low quality)")
        return ImageFont.load_default()

    def _draw_centered_text(
        self,
        draw: ImageDraw.Draw,
        text: str,
        y: int,
        font: ImageFont.FreeTypeFont,
        color: Tuple = (255, 255, 255),
        shadow: bool = True,
        shadow_offset: int = 4,
    ) -> None:
        """Vẽ text căn giữa theo chiều ngang."""
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        x = (self.width - tw) // 2

        if shadow:
            # Drop shadow đen mờ
            for dx, dy in [(-shadow_offset, shadow_offset), (shadow_offset, shadow_offset),
                           (0, shadow_offset * 2)]:
                draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 160))

        draw.text((x, y), text, font=font, fill=color)

    def _draw_date(self, draw: ImageDraw.Draw, date_str: str) -> None:
        """Vẽ date text lớn ở giữa màn hình."""
        font_size = int(self.height * 0.18)  # ~195px ở 1080p
        font = self._get_font(font_size, bold=True)

        bbox = draw.textbbox((0, 0), date_str, font=font)
        th = bbox[3] - bbox[1]
        # Đặt hơi trên giữa
        y = (self.height - th) // 2 - int(self.height * 0.05)

        self._draw_centered_text(draw, date_str, y, font, (255, 255, 255), shadow=True, shadow_offset=6)

    def _draw_program_name(self, draw: ImageDraw.Draw) -> None:
        """Vẽ tên chương trình (FUTURE) bên dưới date."""
        font_size = int(self.height * 0.065)
        font = self._get_font(font_size, bold=True)

        bbox = draw.textbbox((0, 0), self.program_name, font=font)
        date_font_size = int(self.height * 0.18)
        date_font = self._get_font(date_font_size, bold=True)
        date_bbox = draw.textbbox((0, 0), "0000.00.00", font=date_font)
        date_h = date_bbox[3] - date_bbox[1]
        date_y = (self.height - date_h) // 2 - int(self.height * 0.05)

        y = date_y + date_h + int(self.height * 0.025)
        # Màu xám bạc + italic effect bằng shadow
        self._draw_centered_text(
            draw, self.program_name, y, font,
            (220, 200, 255),
            shadow=True, shadow_offset=3,
        )

    def _draw_channel_name(self, draw: ImageDraw.Draw) -> None:
        """Vẽ tên kênh ở góc phải trên."""
        if not self.channel_name:
            return
        font_size = int(self.height * 0.045)
        font = self._get_font(font_size, bold=True)
        margin = int(self.width * 0.025)
        y = int(self.height * 0.04)

        bbox = draw.textbbox((0, 0), self.channel_name, font=font)
        tw = bbox[2] - bbox[0]
        x = self.width - tw - margin

        # Background pill
        pad = 12
        draw.rounded_rectangle(
            [x - pad, y - pad // 2, x + tw + pad, y + (bbox[3] - bbox[1]) + pad // 2],
            radius=10,
            fill=(100, 0, 180, 200),
        )
        draw.text((x, y), self.channel_name, font=font, fill=(255, 255, 255))

    def _draw_hashtag(self, draw: ImageDraw.Draw) -> None:
        """Vẽ hashtag ở góc phải dưới."""
        if not self.hashtag:
            return
        font_size = int(self.height * 0.038)
        font = self._get_font(font_size, bold=False)
        margin = int(self.width * 0.025)

        bbox = draw.textbbox((0, 0), self.hashtag, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = self.width - tw - margin
        y = self.height - th - int(self.height * 0.05)

        draw.text((x + 2, y + 2), self.hashtag, font=font, fill=(0, 0, 0, 140))
        draw.text((x, y), self.hashtag, font=font, fill=(200, 180, 255))

    def _paste_overlay(self, img: Image.Image, overlay_path: Path) -> Image.Image:
        """
        Ghép ảnh overlay (người, logo...) vào góc trái.
        Ảnh được resize proportionally để fit chiều cao.
        """
        try:
            overlay = Image.open(overlay_path).convert("RGBA")
            target_h = int(self.height * 0.85)
            ratio = target_h / overlay.height
            target_w = int(overlay.width * ratio)
            overlay = overlay.resize((target_w, target_h), Image.LANCZOS)

            # Paste ở góc trái dưới
            x = int(self.width * 0.02)
            y = self.height - target_h

            if overlay.mode == "RGBA":
                img.paste(overlay, (x, y), overlay.split()[3])
            else:
                img.paste(overlay, (x, y))
        except Exception as e:
            logger.warning(f"Could not paste overlay image: {e}")

        return img
