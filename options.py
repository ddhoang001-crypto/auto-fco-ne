"""Validate optional settings in persisted upgrade profiles."""

DESTINATION_LEVELS = range(2, 14)
MAX_MATERIALS = 5
DEFAULT_MATERIAL_COUNT = 5
MAX_ATTEMPTS = 999
FLAG_KEYS = ("enforce_material_counts", "beep_on_result", "save_result_images", "continue_on_failure")


def read_options(profile):
    saved = profile.get("options", {})
    if not isinstance(saved, dict):
        raise ValueError("Cài đặt trong hồ sơ không đúng định dạng.")

    flags = {}
    for key in FLAG_KEYS:
        value = saved.get(key, False)
        if type(value) is not bool:
            raise ValueError("Các công tắc trong hồ sơ phải có giá trị bật hoặc tắt.")
        flags[key] = value

    # Lowest card level that continuous mode may fall to and still keep upgrading.
    floor_level = saved.get("floor_level", 1)
    if type(floor_level) is not int or not 1 <= floor_level <= 12:
        raise ValueError("Cấp thấp nhất cho chế độ đập liên tục phải từ +1 đến +12.")

    saved_counts = saved.get("material_counts", {})
    if not isinstance(saved_counts, dict):
        raise ValueError("Bảng số phôi trong hồ sơ không đúng định dạng.")

    counts = {}
    for level in DESTINATION_LEVELS:
        count = saved_counts.get(str(level), DEFAULT_MATERIAL_COUNT)
        if type(count) is not int or not 1 <= count <= MAX_MATERIALS:
            raise ValueError(f"Số phôi cho thẻ đích +{level} phải từ 1 đến {MAX_MATERIALS}.")
        counts[str(level)] = count
    return {**flags, "floor_level": floor_level, "material_counts": counts}
