import asyncio
from agent_framework.ollama import OllamaChatClient
from agent_framework import Agent
from agent_framework.orchestrations import SequentialBuilder

client = OllamaChatClient(model="qwen3:8b")#OllamaChatClient() talks to http://localhost:11434


nurse = Agent(
        client=client,
        name="nurse",
        instructions='''You are a nurse. Summarize the patient's complaint in one short note. Include: complaint, symptoms, and red flags. Use Unknown if needed. Do not ask questions.''',

)

reviewer = Agent(
        client=client,
        name="reviewer",
        instructions='''You are a doctor. Read the nurse note and give a short plan. Include: likely issue and next step. Do not ask questions.''',

)

workflow = SequentialBuilder(participants=[nurse, reviewer]).build()
async def main():
    prompt = input("Provide the prompt:")
    response =  await workflow.run(prompt + " /no_think")
    for output in response.get_outputs():
        for message in output:
            print(f"--- Agent: {message.author_name} ---")
            print(message.text)

asyncio.run(main())