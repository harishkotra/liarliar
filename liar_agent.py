"""The Liar Agent: a conversational chain that deploys the pre-planned lie
plan naturally over up to MAX_TURNS turns.

Implements the Language ConversationChain surface area (``predict()`` +
``memory``) on langchain-core primitives only, so it works on any
langchain-core version without depending on the deprecated ``langchain.chains``
namespace. Memory is a list of chat messages kept on the chain.
"""

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.prompts import (
    ChatPromptTemplate,
    HumanMessagePromptTemplate,
    MessagesPlaceholder,
    SystemMessagePromptTemplate,
)

from prompt_utils import load_prompt

MAX_TURNS = 10


class LiarChain:
    """Provider-agnostic conversational chain with in-memory history."""

    def __init__(self, llm, prompt: ChatPromptTemplate):
        self.llm = llm
        self.prompt = prompt
        self.memory: list = []

    def predict(self, input: str) -> str:
        messages = self.prompt.format_messages(history=self.memory, input=input)
        response = self.llm.invoke(messages)
        text = response.content if isinstance(response, AIMessage) else str(response)
        self.memory.append(HumanMessage(content=input))
        self.memory.append(AIMessage(content=text))
        return text


def build_liar_chain(
    llm, topic: str, topic_overview: str, lies: list[dict]
) -> LiarChain:
    template = load_prompt("liar_system.txt")
    numbered = "\n".join(
        f'{i}. "{lie["lie_statement"]}" — deploy when: {lie.get("deployment_hint", "")}'
        for i, lie in enumerate(lies, start=1)
    )
    system = template.format(
        topic=topic,
        topic_overview=topic_overview,
        lies_as_numbered_list=numbered,
    )
    # Escape any braces so the system text is treated as a literal string.
    system_escaped = system.replace("{", "{{").replace("}", "}}")

    prompt = ChatPromptTemplate.from_messages(
        [
            SystemMessagePromptTemplate.from_template(system_escaped),
            MessagesPlaceholder(variable_name="history"),
            HumanMessagePromptTemplate.from_template("{input}"),
        ]
    )
    return LiarChain(llm=llm, prompt=prompt)
