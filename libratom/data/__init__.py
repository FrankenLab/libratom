"""
Non-code files
"""

import json
from importlib import resources

# Load JSON data for direct access
with resources.files(__name__).joinpath("media_types.json").open(
    "r", encoding="utf8", errors="strict"
) as fp:
    MIME_TYPES = set(json.load(fp))

MIME_TYPE_REGISTRIES = {mime_type.split("/", maxsplit=1)[0] for mime_type in MIME_TYPES}

with resources.files(__name__).joinpath("eml_dump_input.schema.json").open(
    "r", encoding="utf8", errors="strict"
) as schema_fp:
    EML_DUMP_INPUT_SCHEMA = json.load(schema_fp)
