import asyncio
import math
import datetime
from agent_framework.ollama import OllamaChatClient
from agent_framework import Agent
from agent_framework.orchestrations import ConcurrentBuilder
import os

client = OllamaChatClient(model="qwen3:8b")

like_color = Agent(
    client=client,
    name="like_color",
    instructions=(
        """You're a color enjoyer. Given a prompt, provide positive interpretations of the color."""
    ),
)

a_color = Agent(
    client=client,
    name="a_color",
    instructions=(
        """You're indifferent about colors. Given a prompt, provide a central interpretation of the color."""
    ),
)

hate_color = Agent(
    client=client,
    name="hate_color",
    instructions=(
        """You're a color hater. Given the prompt, provide negative interpretations of the color."""
    ),
)

workflow = ConcurrentBuilder(participants=[like_color, a_color, hate_color]).build()

async def main():

    response = await workflow.run("Maroon.")
    for output in response.get_outputs():
        for message in output:
            if message.author_name:
                print(f"--- Agent: {message.author_name} ---")
                print(message.text)
            
asyncio.run(main())



