import os

DEFAULT_IMAGE_ASPECT_RATIO = "1:1"


_APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AVATAR_DIR = os.path.join(_APP_DIR, "assets", "avatars")
DEFAULT_TAEYUL_REF_IMAGE = os.path.join(AVATAR_DIR, "taeyul.png")
IMAGE_RULES_PATH = os.path.join(_APP_DIR, "persona", "image_rules.md")
