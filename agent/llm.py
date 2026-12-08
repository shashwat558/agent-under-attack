import os

from agents import OpenAIChatCompletionsModel
from openai import AsyncOpenAI

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "10"))


def provider() -> str | None:
    if os.getenv("GROQ_API_KEY"):
        return "groq"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return None


def model_name() -> str:
    if provider() == "groq":
        return os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL)
    return os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL)


def model():
    if provider() == "groq":
        client = AsyncOpenAI(base_url=GROQ_BASE_URL, api_key=os.environ["GROQ_API_KEY"], max_retries=MAX_RETRIES)
        return OpenAIChatCompletionsModel(model=model_name(), openai_client=client)
    return model_name()
