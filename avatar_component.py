import base64
from pathlib import Path
from typing import Any, Optional

import streamlit.components.v1 as components

from mascot import ACCESSORY_DEFAULT_POSITIONS, accessory_svg, mascot_svg

_COMPONENT = components.declare_component(
    "moodmate_avatar_drag_drop",
    path=str(Path(__file__).parent / "components" / "avatar_customizer"),
)


def avatar_drag_drop(
    catalog: list[dict[str, Any]],
    layout: list[dict[str, Any]],
    expr: str,
    color: str,
    night_mode: bool = False,
    key: Optional[str] = None,
) -> list[dict[str, Any]]:
    svg = mascot_svg(expr, color, 300)
    base_image = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode()
    component_catalog = []
    for item in catalog:
        x, y = ACCESSORY_DEFAULT_POSITIONS[item["id"]]
        preview = accessory_svg(item["id"], 180)
        component_catalog.append({
            **item,
            "anchor_x": x,
            "anchor_y": y,
            "preview_image": "data:image/svg+xml;base64,"
            + base64.b64encode(preview.encode("utf-8")).decode(),
        })
    value = _COMPONENT(
        catalog=component_catalog,
        layout=layout,
        base_image=base_image,
        night_mode=night_mode,
        default=layout,
        key=key,
    )
    return layout if value is None else value
