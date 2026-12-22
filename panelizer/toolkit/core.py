from pathlib import Path
from typing import Tuple, List

from PIL import Image, ImageOps, UnidentifiedImageError


class Toolkit:
    """
    A static container for all image processing business logic for Panelizer.
    Updated to support dynamic output directory naming via settings.
    """
    RATIO_MAP = {
        "3:4": 3 / 4,
        "4:5": 4 / 5,
        "2:3": 2 / 3,
        "9:16": 9 / 16,
        "3:2": 3 / 2,
        "16:9": 16 / 9,
    }
    COLOR_MAP = {
        "white": "#FFFFFF",
        "black": "#000000",
        "lightgray": "#D3D3D3",
        "darkgray": "#333333",
    }

    WIDE_ASPECT = 3 / 2
    # Exports are rarely an exact 3:2 (2048x1366, 6016x4016), so anything within 2% still counts
    WIDE_TOLERANCE = 0.02
    MAX_STACK_ASPECT = 2.2
    FILENAME_SUFFIX = "_pan"

    @staticmethod
    def prepare_queue(files: List[str], settings: dict) -> List[Tuple[List[str], dict]]:
        """
        Groups files into payloads. Handles logic for stacking landscape images.
        Landscape panels never stack, since a landscape image already fits one of those by itself.
        Returns a list of payloads: ([file_paths...], settings_dict)
        """
        panel_ratio = Toolkit._chosen_ratio(settings)
        is_landscape = panel_ratio is not None and panel_ratio > 1
        if not settings.get("stack_landscape_images") or is_landscape:
            return [([f], settings) for f in files]

        queue = []
        skip_count = 0
        limit = len(files)

        for i in range(limit):
            if skip_count > 0:
                skip_count -= 1
                continue

            current_file = files[i]
            stack_candidates = [current_file]

            if Toolkit._is_stackable(current_file):
                for j in range(1, 3):
                    if i + j < limit:
                        next_file = files[i + j]
                        if Toolkit._are_compatible(current_file, next_file):
                            stack_candidates.append(next_file)
                        else:
                            break
                    else:
                        break
            if len(stack_candidates) > 1:
                queue.append((stack_candidates, settings))
                skip_count = len(stack_candidates) - 1
            else:
                queue.append(([current_file], settings))

        return queue

    @staticmethod
    def get_queue_names(files: List[str], settings: dict) -> List[str]:
        """Generates display names for the Loading Screen."""
        payloads = Toolkit.prepare_queue(files, settings)
        names = []
        for path_list, _ in payloads:
            if len(path_list) > 1:
                names.append(f"Stack ({len(path_list)}): {Path(path_list[0]).name}...")
            else:
                names.append(Path(path_list[0]).name)
        return names

    @staticmethod
    def _is_stackable(file_path: str) -> bool:
        """Checks if an image is suitable for stacking (Wide > 16:9 BUT < 2.2)."""
        try:
            with Image.open(file_path) as img:
                ratio = img.width / img.height
                # Must be wide enough (1.77) but not SO wide that it should be a panorama (2.2)
                return 1.77 < ratio < Toolkit.MAX_STACK_ASPECT
        except (OSError, UnidentifiedImageError):
            return False

    @staticmethod
    def _are_compatible(file1: str, file2: str) -> bool:
        """
        Checks if two images should be stacked together.
        1. Both must be wide (within stackable range).
        2. Ratios must be similar (within tolerance).
        """
        try:
            with Image.open(file1) as img1, Image.open(file2) as img2:
                r1 = img1.width / img1.height
                r2 = img2.width / img2.height

                if not (1.77 < r2 < Toolkit.MAX_STACK_ASPECT):
                    return False
                # Allow 5% deviation
                if abs(r1 - r2) / r1 > 0.05:
                    return False

                return True
        except (OSError, UnidentifiedImageError):
            return False

    @staticmethod
    def process_image(payload: tuple[list[str], dict]) -> bool:
        """
        Main worker. Accepts a LIST of file paths.
        """
        file_paths, settings = payload

        valid_paths = [Path(p) for p in file_paths if Path(p).exists()]
        if not valid_paths:
            return False

        path = valid_paths[0]
        try:
            if len(valid_paths) > 1:
                Toolkit._render_stack(valid_paths, settings)
                return True
            with Image.open(path) as source:
                Toolkit._render_image(ImageOps.exif_transpose(source), settings, path)
            return True

        except (OSError, UnidentifiedImageError, ValueError, TypeError) as e:
            out_name = settings.get("output_dir_name", "panelizer_output")
            output_dir = path.parent / out_name
            output_dir.mkdir(exist_ok=True)

            fail_file = output_dir / f"{path.name}.failed"
            error_msg = f"Export failed for {path.name} (or stack).\nDetails: {e}"

            try:
                with open(fail_file, "w", encoding="utf-8") as f:
                    f.write(error_msg)
            except OSError:
                pass
            return False

    @staticmethod
    def _chosen_ratio(settings: dict) -> float | None:
        """Returns the panel ratio picked in the settings, or None if the image should keep its own."""
        if settings.get("layout") == "uniform":
            pad_data = settings.get("padding") or {}
            return Toolkit.RATIO_MAP.get(pad_data.get("enforcement"))
        return Toolkit.RATIO_MAP.get(settings.get("canvas_ratio")) or 4 / 5

    @staticmethod
    def _is_inward(settings: dict) -> bool:
        """Checks if the border should be drawn over the image, instead of around it."""
        pad_data = settings.get("padding") or {}
        return settings.get("layout") == "uniform" and pad_data.get("orientation") != "outward"

    @staticmethod
    def _uniform_border(settings: dict) -> float:
        """Returns the uniform border as a fraction of the panel's height."""
        pad_data = settings.get("padding") or {}
        return (pad_data.get("uniform") or 5) / 100

    @staticmethod
    def _panel_size(ratio: float, settings: dict) -> Tuple[int, int]:
        """Returns the panel's (width, height). The size from the settings is always the shorter side."""
        short_side = int(settings.get("short_side") or 2500)
        if ratio < 1:
            return short_side, round(short_side / ratio)
        return round(short_side * ratio), short_side

    @staticmethod
    def _margins(panel_w: int, panel_h: int, settings: dict) -> Tuple[int, int, int, int]:
        """Returns the space around the image (left, right, top, bottom) in pixels."""
        if settings.get("layout") == "uniform":
            border_px = int(panel_h * Toolkit._uniform_border(settings))
            return border_px, border_px, border_px, border_px

        pad_data = settings.get("padding") or {}
        return (
            int(panel_w * (pad_data.get("left") or 0) / 100),
            int(panel_w * (pad_data.get("right") or 0) / 100),
            int(panel_h * (pad_data.get("top") or 0) / 100),
            int(panel_h * (pad_data.get("bottom") or 0) / 100),
        )

    @staticmethod
    def _is_wide(img: Image.Image, settings: dict) -> bool:
        """
        Checks if an image should be split into multiple panels.
        A 3:2 image makes two clean 3:4 panels with a uniform border, but stays whole when framed.
        """
        ratio = img.width / img.height
        if settings.get("layout") == "uniform":
            return ratio >= Toolkit.WIDE_ASPECT * (1 - Toolkit.WIDE_TOLERANCE)
        return ratio > Toolkit.WIDE_ASPECT

    @staticmethod
    def _pick_panel_count(strip_ratio: float, panel_ratio: float) -> int:
        """
        Picks how many equal panels to cut a strip into, so that the least of it gets cropped.
        Fewer panels crop the width, more panels crop the height.
        """
        exact = strip_ratio / panel_ratio
        count = max(1, int(exact))
        kept_with_fewer = count / exact
        kept_with_more = exact / (count + 1)
        return count + 1 if kept_with_more > kept_with_fewer else count

    @staticmethod
    def _plan_panels(img: Image.Image, settings: dict) -> Tuple[int, float]:
        """
        Returns how many panels the image needs and their ratio.
        Without a chosen ratio, the panels split the image evenly and get as close to 3:4 as they can.
        """
        chosen_ratio = Toolkit._chosen_ratio(settings)
        img_ratio = img.width / img.height

        # The ratio of the uncropped image with its margins
        if Toolkit._is_inward(settings):
            strip_ratio = img_ratio
        elif settings.get("layout") == "uniform":
            borders = 2 * Toolkit._uniform_border(settings)
            strip_ratio = img_ratio * (1 - borders) + borders
        else:
            pad_data = settings.get("padding") or {}
            pads_x = ((pad_data.get("left") or 0) + (pad_data.get("right") or 0)) / 100
            pads_y = ((pad_data.get("top") or 0) + (pad_data.get("bottom") or 0)) / 100
            strip_ratio = img_ratio * (1 - pads_y) + pads_x * chosen_ratio

        count = 1
        if settings.get("split_wide_images") and Toolkit._is_wide(img, settings):
            count = Toolkit._pick_panel_count(strip_ratio, chosen_ratio or Toolkit.RATIO_MAP["3:4"])
        return count, chosen_ratio or strip_ratio / count

    @staticmethod
    def _render_image(img: Image.Image, settings: dict, path: Path) -> None:
        """
        Lays the image out onto one strip and cuts it into equal panels, so that they always line up.
        An image that is not wide makes a strip of one panel.
        """
        count, ratio = Toolkit._plan_panels(img, settings)
        panel_w, panel_h = Toolkit._panel_size(ratio, settings)
        left, right, top, bottom = Toolkit._margins(panel_w, panel_h, settings)
        strip_w = count * panel_w
        area_w, area_h = Toolkit._check_area(strip_w - left - right, panel_h - top - bottom)

        if Toolkit._is_inward(settings):
            art = ImageOps.fit(img, (strip_w, panel_h), method=Image.Resampling.LANCZOS)
            art = art.crop((left, top, left + area_w, top + area_h))
        elif count > 1 or Toolkit._chosen_ratio(settings) is None:
            art = ImageOps.fit(img, (area_w, area_h), method=Image.Resampling.LANCZOS)
        else:
            art = ImageOps.contain(img, (area_w, area_h), method=Image.Resampling.LANCZOS)

        strip = Toolkit._new_canvas(strip_w, panel_h, settings)
        strip.paste(art, (left + (area_w - art.width) // 2, top + (area_h - art.height) // 2))

        for i in range(count):
            panel = strip.crop((i * panel_w, 0, (i + 1) * panel_w, panel_h))
            part = f"_{i + 1}" if count > 1 else ""
            Toolkit._save_panel(panel, settings, f"{path.stem}{part}{Toolkit.FILENAME_SUFFIX}", path.parent)

    @staticmethod
    def _render_stack(paths: List[Path], settings: dict) -> None:
        """
        Vertically stacks multiple images onto one panel.
        """
        images = [Image.open(p) for p in paths]
        gaps = len(images) - 1
        # The height of the stacked images, relative to their shared width
        stack_h = sum(img.height / img.width for img in images)

        ratio = Toolkit._chosen_ratio(settings)
        crops_to_fit = ratio is not None and Toolkit._is_inward(settings)
        if ratio is None:
            border = Toolkit._uniform_border(settings)
            ratio = (1 - (2 + gaps) * border) / stack_h + 2 * border
            if ratio <= 2 * border:
                raise ValueError("The border leaves no room for the images.")

        panel_w, panel_h = Toolkit._panel_size(ratio, settings)
        left, right, top, bottom = Toolkit._margins(panel_w, panel_h, settings)
        gap_px = top
        area_w, area_h = Toolkit._check_area(
            panel_w - left - right,
            panel_h - top - bottom - (gaps * gap_px)
        )

        if crops_to_fit:
            sizes = [(area_w, area_h // len(images))] * len(images)
        else:
            img_w = min(area_w, area_h / stack_h)
            sizes = [(round(img_w), round(img_w * img.height / img.width)) for img in images]

        canvas = Toolkit._new_canvas(panel_w, panel_h, settings)
        current_y = top + (area_h - sum(h for _, h in sizes)) // 2
        for img, (w, h) in zip(images, sizes):
            art = ImageOps.fit(img, (w, h), method=Image.Resampling.LANCZOS)
            canvas.paste(art, (left + (area_w - w) // 2, current_y))
            current_y += h + gap_px

        Toolkit._save_panel(canvas, settings, f"{paths[0].stem}_stacked", paths[0].parent)

    @staticmethod
    def _check_area(w: int, h: int) -> Tuple[int, int]:
        """Returns the area left for the image, or fails if there is none."""
        if w < 1 or h < 1:
            raise ValueError("The border leaves no room for the image.")
        return w, h

    @staticmethod
    def _new_canvas(w: int, h: int, settings: dict) -> Image.Image:
        """Creates an empty canvas in the chosen background color."""
        color_name = settings.get("background_color") or "white"
        return Image.new("RGB", (w, h), Toolkit.COLOR_MAP.get(color_name, "#FFFFFF"))

    @staticmethod
    def _save_panel(panel: Image.Image, settings: dict, stem: str, source_dir: Path) -> None:
        """Saves a finished panel into the output directory."""
        output_dir = source_dir / settings.get("output_dir_name", "panelizer_output")
        output_dir.mkdir(exist_ok=True)
        panel.save(output_dir / f"{stem}.jpg", quality=95, subsampling=0)
