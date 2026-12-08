import logging
import os

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

logger = logging.getLogger("agents")

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are a construction safety officer. Use only the facts given. Do not "
     "add violations, people, injuries, objects or measurements that are not "
     "listed. Detections come from a computer vision model and may be wrong, "
     "so advise verification on site. Distances are image-space only.\n"
     "{format_instructions}"),
    ("human", "Incident facts:\n{facts}"),
])


class Advice(BaseModel):
    summary: str = Field(description="two sentences explaining the incident and its risk")
    corrective_actions: list[str] = Field(min_length=1, max_length=5)
    preventive_measures: list[str] = Field(min_length=1, max_length=5)


def get_llm():
    """A chat model if an API key is configured, otherwise None."""
    key = os.getenv("OPENAI_API_KEY", "").strip()
    if not key:
        return None
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=os.getenv("LLM_MODEL", "gpt-4o-mini"), api_key=key,
                      base_url=os.getenv("OPENAI_BASE_URL") or None,
                      temperature=0.2, timeout=30, max_retries=1)


def ask_for_advice(llm, facts):
    parser = PydanticOutputParser(pydantic_object=Advice)
    chain = PROMPT | llm | parser
    return chain.invoke({"facts": facts,
                         "format_instructions": parser.get_format_instructions()})
