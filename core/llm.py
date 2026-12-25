"""Talks to the AI model (through Groq) and streams its replies."""

import groq

from core.config import GROQ_API_KEY, GROQ_MODEL, MAX_TOKENS

# Tells the AI how to behave. Sent at the start of every request.
SYSTEM_PROMPT = """You are a friendly personal assistant for a college student.
Help with understanding topics, solving doubts, and planning studies.
Explain in simple words, step by step, with short examples.
If you are not sure about something, say so instead of guessing."""


class AssistantError(Exception):
    """A problem we can explain to the user in simple words."""


def get_client() -> groq.Groq:
    """Create the Groq client, or explain that the key is missing."""
    if not GROQ_API_KEY:
        raise AssistantError(
            "No Groq API key found. Add GROQ_API_KEY to the .env file, then restart the app."
        )
    return groq.Groq(api_key=GROQ_API_KEY)


def stream_reply(messages: list[dict]):
    """Send the whole conversation to the AI and yield the reply piece by piece."""
    client = get_client()
    try:
        stream = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + messages,
            max_completion_tokens=MAX_TOKENS,
            stream=True,
        )
        for chunk in stream:
            # Some chunks carry no answer text (for example the last one)
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    # Specific problems first, general ones last
    except groq.AuthenticationError as error:
        raise AssistantError("Your Groq API key is not valid. Check it in the .env file.") from error
    except groq.RateLimitError as error:
        raise AssistantError("Groq's usage limit was reached. Wait a minute and try again. "
                             "If it keeps happening, you may have used up today's limit.") from error
    except groq.APIStatusError as error:
        if error.status_code == 413:
            raise AssistantError("This chat is too long for your Groq limit. Start a new chat.") from error
        raise AssistantError(f"Groq could not answer (error {error.status_code}). Try again later.") from error
    except groq.APIConnectionError as error:
        raise AssistantError("Could not reach Groq. Check your internet connection.") from error
    except groq.APIError as error:
        raise AssistantError("Groq stopped in the middle of the reply. Please try again.") from error
