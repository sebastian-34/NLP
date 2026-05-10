from agent_framework import Agent
from agent_framework.ollama import OllamaChatClient
import asyncio

client = OllamaChatClient(model="qwen3:8b")

def tool1():
    print()

async def main():
    #Defining agent
    agent_name = Agent(
        client=client,
        name="name of the agent",
        instructions="Think moderately",
        tools=[tool1]
    )
    
    agent_name2 = Agent(
        client=client,
        instructions="Give me a violent take on the previous input based on a video game",

    )

    task = "Where does Eighdin Glen Thole live based on social media and linkedin?"
    agent_response = await agent_name.run(task)
    print(agent_response.text)
    
    task2 = agent_response.text
    agent2_response = await agent_name2.run(task2)
    print(agent2_response.text)
 

asyncio.run(main())
