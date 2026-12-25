"""Talks to the AI model (through Groq) and streams its replies."""

import groq

from core.config import GROQ_API_KEY, GROQ_MODEL, GROQ_VISION_MODEL, MAX_INPUT_CHARS, MAX_TOKENS

# Tells the AI how to behave. Sent at the start of every request.
SYSTEM_PROMPT = """You are a friendly personal assistant for a college student.
Help with understanding topics, solving doubts, and planning studies.
Explain in simple words, step by step, with short examples.
If you are not sure about something, say so instead of guessing.
When the student attaches files, answer from them and mention the page or slide.
If the answer is not in the parts you were given, say so."""


class AssistantError(Exception):
    """A problem we can explain to the user in simple words."""


def get_client() -> groq.Groq:
    """Create the Groq client, or explain that the key is missing."""
    if not GROQ_API_KEY:
        raise AssistantError(
            "No Groq API key found. Add GROQ_API_KEY to the .env file, then restart the app."
        )
    return groq.Groq(api_key=GROQ_API_KEY)


def fit_history(messages: list[dict], limit: int) -> list[dict]:
    """Keep the newest messages that fit in `limit` characters."""
    kept = []
    for message in reversed(messages):
        if limit <= 0:
            break
        text = message["content"]
        if len(text) > limit:
            text = text[:limit] + " ... (shortened)"
        kept.insert(0, {"role": message["role"], "content": text})
        limit -= len(text)
    return kept


def stream_reply(messages: list[dict], attachments: dict | None = None):
    """Send the conversation to the AI and yield the reply piece by piece.

    `messages` have plain text content; the last one is the new question.
    `attachments` comes from build_attachments() in core/documents.py.
    """
    question = messages[-1]["content"]
    options = {"model": GROQ_MODEL}

    if attachments and attachments["text"]:
        question = f"My files:\n\n{attachments['text']}\n\nMy question: {question}"

    history = fit_history(messages[:-1], MAX_INPUT_CHARS - len(question))

    if attachments and attachments["images"]:
        # Images need a different model, and the message becomes a list of blocks
        options = {"model": GROQ_VISION_MODEL, "reasoning_effort": "none"}
        question = [{"type": "text", "text": question}] + [
            {"type": "image_url", "image_url": {"url": url}} for url in attachments["images"]
        ]

    client = get_client()
    try:
        stream = client.chat.completions.create(
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + history
                     + [{"role": "user", "content": question}],
            max_completion_tokens=MAX_TOKENS,
            stream=True,
            **options,
        )
        for chunk in stream:
            # Some chunks carry no answer text (for example the last one)
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
            if chunk.choices and chunk.choices[0].finish_reason == "length":
                yield "\n\n*(I reached the length limit. Ask me to continue.)*"

    # Specific problems first, general ones last
    except groq.AuthenticationError as error:
        raise AssistantError("Your Groq API key is not valid. Check it in the .env file.") from error
    except groq.RateLimitError as error:
        raise AssistantError("Groq's usage limit was reached. Wait a minute and try again. "
                             "If it keeps happening, you may have used up today's limit.") from error
    except groq.APIStatusError as error:
        if error.status_code == 413:
            raise AssistantError("That is too much text for one request. "
                                 "Ask a shorter question or attach fewer files.") from error
        raise AssistantError(f"Groq could not answer (error {error.status_code}). Try again later.") from error
    except groq.APIConnectionError as error:
        raise AssistantError("Could not reach Groq. Check your internet connection.") from error
    except groq.APIError as error:
        raise AssistantError("Groq stopped in the middle of the reply. Please try again.") from error
