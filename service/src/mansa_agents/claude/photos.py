"""Which product each photo shows, for photos whose file names don't say.

Claude sees small copies of the photos and the order's products (SKU, name,
finish, fabric) and names a SKU per photo, or none when it can't tell. Code
then files the photos; Gabriel sees every assignment before anything moves.
"""

from __future__ import annotations

import base64
import logging

import anthropic
from anthropic.types.beta import BetaContentBlockParam
from pydantic import Field

from .reader import RefusedError
from .schemas import _Strict

logger = logging.getLogger(__name__)
BATCH = 20  # photos per request


class PhotoMatch(_Strict):
    photo: str = Field(description="The photo's label, such as 'photo 3'")
    sku: str | None = Field(description="The SKU it shows, or null when unsure")
    reason: str = Field(description="What in the photo decided it, in a few words")


class PhotoMatches(_Strict):
    matches: list[PhotoMatch]


INSTRUCTIONS = """\
You sort product photos for Mansa Furniture. You get a list of the products in \
an order and some photos. For each photo, name the SKU of the product it shows.

Products of the same model differ by finish, wood, fabric or leather colour, so \
look at colour and material as well as shape. When a photo could be two \
products, or shows none of them (a carton, a label, a detail you can't place), \
give sku null and say why. Never guess.
"""


async def match_photos(
    client: anthropic.AsyncAnthropic,
    *,
    model: str,
    products: list[str],
    photos: list[tuple[str, bytes]],
) -> list[PhotoMatch]:
    """photos: (label, small JPEG). products: one line per product."""
    found: list[PhotoMatch] = []
    for start in range(0, len(photos), BATCH):
        batch = photos[start : start + BATCH]
        content: list[BetaContentBlockParam] = [
            {"type": "text", "text": "Products in the order:\n" + "\n".join(products)}
        ]
        for label, data in batch:
            content.append({"type": "text", "text": label})
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": base64.standard_b64encode(data).decode("ascii"),
                    },
                }
            )
        content.append({"type": "text", "text": "Name the SKU each photo shows."})
        response = await client.beta.messages.parse(
            model=model,
            max_tokens=4000,
            system=INSTRUCTIONS,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": "medium"},
            output_format=PhotoMatches,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RefusedError(str(response.stop_details))
        parsed = response.parsed_output
        if parsed is None:
            raise ValueError("Claude returned no structured output.")
        logger.info(
            "match_photos %s photos in=%s out=%s",
            len(batch),
            response.usage.input_tokens,
            response.usage.output_tokens,
        )
        found += parsed.matches
    return found
