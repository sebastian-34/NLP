import asyncio
from agent_framework.ollama import OllamaChatClient
from agent_framework import Agent
from agent_framework.orchestrations import GroupChatBuilder

client = OllamaChatClient(model="qwen3:8b")#OllamaChatClient() talks to http://localhost:11434

# Create a researcher agent
collector = Agent(
    client=client,
    name="collector",
    description="Collects relevant information for the developer.",
    instructions="Gather concise facts that help answer the question. Be brief and factual.",
)

# Create a writer agent
developer = Agent(
    client=client,
    name="Developer",
    description="Synthesizes polished code using gathered information.",
    instructions="Compose clear, structured code based answers using any notes provided. Be comprehensive.",
)
# Round-robin selector: picks the next participant in order each round
def round_robin(state):
    names = list(state.participants)
    return names[state.current_round % len(names)]

# Build group chat with a round-robin selector
workflow = GroupChatBuilder(
    participants=[collector, developer],
    # Stop after 4 assistant messages
    termination_condition=lambda messages: sum(1 for msg in messages if msg.role == "assistant") >= 4,
    selection_func=round_robin,
).build()

async def main():
    prompt = input("Provide the prompt (code idea):")
    response =  await workflow.run(prompt + " /no_think")
    for output in response.get_outputs():
        for message in output:
            print(f"--- Agent: {message.author_name} ---")
            print(message.text)

asyncio.run(main())