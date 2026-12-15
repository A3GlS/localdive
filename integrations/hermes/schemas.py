"""Tool schemas: the names, descriptions and parameters Hermes shows the model.

They are sent with every turn, so each description leads with when to call the tool and stays short.
"""

from __future__ import annotations

_TARGET = {
    "type": "string",
    "description": 'What to act on, described as a person would: "the blue Send button", '
    '"the File menu", "the search field".',
}

SCHEMAS = {
    "localdive_screenshot": {
        "name": "localdive_screenshot",
        "description": (
            "Look at the user's screen. Call it before locating or acting when you need to see the "
            "current state, and to check the result after an action. Returns the screenshot "
            "path, "
            "image size and monitor layout."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "monitor": {
                    "type": "integer",
                    "description": "Monitor index, 0-based. Leave out for all monitors.",
                },
                "max_side": {
                    "type": "integer",
                    "description": "Longest side of the image in pixels. Default 1280.",
                },
            },
        },
    },
    "localdive_locate": {
        "name": "localdive_locate",
        "description": (
            "Find one element on screen by description and return its position and box without "
            "clicking. Use it when the user asks where something is, or before a click that must "
            "be exact."
        ),
        "parameters": {"type": "object", "required": ["target"], "properties": {"target": _TARGET}},
    },
    "localdive_click": {
        "name": "localdive_click",
        "description": (
            "Click on the user's screen. Give a target description, or x and y from a screenshot. "
            "Set double for a double click, or button for right or middle. Risky actions are "
            "confirmed by localdive itself."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "target": _TARGET,
                "x": {
                    "type": "integer",
                    "description": "Global screen x coordinate, when no target is given.",
                },
                "y": {
                    "type": "integer",
                    "description": "Global screen y coordinate, when no target is given.",
                },
                "button": {
                    "type": "string",
                    "enum": ["left", "right", "middle"],
                    "description": "Mouse button. Default left.",
                },
                "double": {"type": "boolean", "description": "Double click. Default false."},
            },
        },
    },
    "localdive_type": {
        "name": "localdive_type",
        "description": (
            "Type text into the focused field, or into a target element after clicking it. Set "
            "enter to press Enter after typing. Use press_keys for shortcuts, not this."
        ),
        "parameters": {
            "type": "object",
            "required": ["text"],
            "properties": {
                "text": {"type": "string", "description": "The exact text to type."},
                "target": _TARGET,
                "enter": {
                    "type": "boolean",
                    "description": "Press Enter after typing. Default false.",
                },
            },
        },
    },
    "localdive_keys": {
        "name": "localdive_keys",
        "description": (
            'Press a key or a combination, for example ["ctrl", "s"], ["cmd", "tab"] or '
            '["enter"]. Keys are pressed together and released in reverse order.'
        ),
        "parameters": {
            "type": "object",
            "required": ["keys"],
            "properties": {
                "keys": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": 'Key names in order, for example ["ctrl", "shift", "t"].',
                }
            },
        },
    },
    "localdive_scroll": {
        "name": "localdive_scroll",
        "description": (
            "Scroll the window under the cursor, or scroll at a target element. Amount is in wheel "
            "steps, 5 by default."
        ),
        "parameters": {
            "type": "object",
            "required": ["direction"],
            "properties": {
                "direction": {
                    "type": "string",
                    "enum": ["up", "down", "left", "right"],
                    "description": "Scroll direction.",
                },
                "amount": {"type": "integer", "description": "Wheel steps, 1 to 100. Default 5."},
                "target": _TARGET,
            },
        },
    },
    "localdive_open": {
        "name": "localdive_open",
        "description": (
            "Open an app, a URL or a file path on the user's machine. Use it for the first step of "
            "a task that starts outside the current window."
        ),
        "parameters": {
            "type": "object",
            "required": ["what"],
            "properties": {
                "what": {
                    "type": "string",
                    "description": 'App name, URL or path: "Safari", "https://example.com", '
                    '"report.pdf".',
                }
            },
        },
    },
    "localdive_point": {
        "name": "localdive_point",
        "description": (
            "Show the user where something is without clicking: a ring or box on screen and an "
            "optional note, spoken out loud. This is the Show me action; use it when the user "
            "wants "
            "guidance only."
        ),
        "parameters": {
            "type": "object",
            "required": ["target"],
            "properties": {
                "target": _TARGET,
                "note": {
                    "type": "string",
                    "description": "One short sentence to say with the highlight.",
                },
            },
        },
    },
    "localdive_say": {
        "name": "localdive_say",
        "description": (
            "Speak text out loud through localdive's local voice. Use it when the user asked to be "
            "told."
        ),
        "parameters": {
            "type": "object",
            "required": ["text"],
            "properties": {"text": {"type": "string", "description": "What to say."}},
        },
    },
    "localdive_listen": {
        "name": "localdive_listen",
        "description": (
            "Record the microphone for a few seconds and return the transcript. Use it only when "
            "the user asked you to listen or the task needs spoken input."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "seconds": {
                    "type": "number",
                    "description": "Recording length in seconds, 0.5 to 120. Default 8.",
                }
            },
        },
    },
    "localdive_run_task": {
        "name": "localdive_run_task",
        "description": (
            "Hand a whole goal to localdive's own agent loop: it captures the screen, grounds each "
            "target, acts and stops at the goal. mode do clicks and types; mode show points and "
            "explains without clicking; mode auto routes the request first. Use it for multi-step "
            "tasks instead of calling the "
            "single-step tools in a row."
        ),
        "parameters": {
            "type": "object",
            "required": ["goal"],
            "properties": {
                "goal": {
                    "type": "string",
                    "description": "The task in one sentence, as the user stated it.",
                },
                "mode": {
                    "type": "string",
                    "enum": ["do", "show", "auto"],
                    "description": "do acts; show points and explains; auto routes. Default do.",
                },
                "max_steps": {
                    "type": "integer",
                    "description": "Step limit, 1 to 200. Default 25.",
                },
            },
        },
    },
    "localdive_status": {
        "name": "localdive_status",
        "description": (
            "Check whether localdive is ready: setup state, configured providers and models, and "
            "the overlay. Call it first when a localdive tool failed and the user asks why."
        ),
        "parameters": {"type": "object", "properties": {}},
    },
}
