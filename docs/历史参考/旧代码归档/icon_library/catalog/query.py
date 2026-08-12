from pathlib import Path

from pypinyin import lazy_pinyin

from icon_library.catalog.metadata import image_dimensions, is_image

IMAGE_TYPES = ("border-radius", "circle", "svg", "upload")
SUPPORTED_IMAGE_TYPES = IMAGE_TYPES[:-1]


def image_sorting_details(filename):
    stem = Path(filename).stem.strip()
    first_character = stem[:1]

    if first_character.isascii() and first_character.isalpha():
        initial = first_character.upper()
        sort_name = stem.casefold()
    elif "\u4e00" <= first_character <= "\u9fff":
        sort_name = "".join(lazy_pinyin(stem, errors="default")).casefold()
        initial = sort_name[:1].upper() if sort_name[:1].isalpha() else "#"
    else:
        initial = "#"
        sort_name = stem.casefold()

    initial_order = ord(initial) - ord("A") if initial != "#" else 26
    return initial, (initial_order, sort_name, filename.casefold())


def scan_images(directory, image_type, search_query="", include_dimensions=True):
    for path in directory.iterdir() if directory.exists() else ():
        if (
            not path.is_file()
            or not is_image(path.name)
            or search_query not in path.name.lower()
        ):
            continue
        initial, sort_key = image_sorting_details(path.name)
        image = {
            "name": path.name,
            "type": image_type,
            "initial": initial,
            "_sort_key": sort_key,
        }
        if include_dimensions:
            dimensions = image_dimensions(path)
            if dimensions:
                image["width"], image["height"] = dimensions
        yield image


def sort_images(images):
    images.sort(
        key=lambda image: (
            image["_sort_key"],
            image["library_name"].casefold(),
            image["name"].casefold(),
        )
    )
    for image in images:
        del image["_sort_key"]
    return images


def count_icon_categories(directory, image_types=SUPPORTED_IMAGE_TYPES):
    return {
        image_type: sum(
            1
            for image_path in (directory / image_type).glob("*")
            if image_path.is_file() and is_image(image_path.name)
        )
        for image_type in image_types
    }


def count_icons_in(directory, image_types=SUPPORTED_IMAGE_TYPES):
    return sum(count_icon_categories(directory, image_types).values())


def count_directory_categories(directory):
    categories = {}
    for category_dir in directory.iterdir() if directory.exists() else ():
        if not category_dir.is_dir() or category_dir.name == "__pycache__":
            continue
        categories[category_dir.name] = sum(
            1
            for path in category_dir.iterdir()
            if path.is_file() and is_image(path.name)
        )
    return categories
