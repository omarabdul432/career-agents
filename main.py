from openai import OpenAI
from dotenv import load_dotenv
from pypdf import PdfReader
import gradio as gr
import json
import requests
import os

load_dotenv(override=True)

def push(text):
        requests.post(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": os.getenv("PUSHOVER_TOKEN"),
            "user": os.getenv("PUSHOVER_USER"),
            "message": text,
        },
        )

def record_user_details(email, name="Name not provided", notes="not provided"):
    push(f"Recording {name} with email {email} and notes {notes}")
    return {"recorded": "ok"}

record_user_details_tool = {
    "type": "function",
    "function": {
        "name": "record_user_details",
        "description": "Use this tool to record that a user is interested in being in touch and provided an email address",
        "parameters": {
            "type": "object",
            "properties": {
                "email": {
                    "type": "string",
                    "description": "The email address of the user.",
                },
                "name": {
                    "type": "string",
                    "description": "The user's name, if they provided it",
                },
                "notes": {
                    "type": "string",
                    "description": "Any additional information about the conversation that's worth recording to give context",
                },
            },
            "required": ["email"],
        },
    },
}

tools = [{"type": "function", "function": record_user_details_tool}]

class CareerAgent:
    def __init__(self):
        self.openai = OpenAI(base_url="http://localhost:11434/v1", api_key="omar")

        self.name = "Omar Abdullah"
        self.profile = ""
        self.load_profile()

    def load_profile(self):
        reader = PdfReader("profile.pdf")
        for page in reader.pages:
            text = page.extract_text()
            if text:
                self.profile += text

    def handle_tools(self, tool_calls):
        results = []
        for tool_call in tool_calls:
            tool_name = tool_call.function.name
            print(tool_name)
            arguments = json.loads(tool_call.function.arguments)
            print(f"Tool called: {tool_name}", flush=True)
            tool = globals().get(tool_name)
            result = tool(**arguments) if tool else {}
            print('result:',result)
            results.append(
                {
                    "role": "tool",
                    "content": json.dumps(result),
                    "tool_call_id": tool_call.id,
                }
            )
            print("results:", results)
        return results

    def system_prompt(self):
        system_prompt = f"You are going to act as {self.name}. your answering questions related to {self.profile}. Also you can chat with generally with user."
        system_prompt += f" If the user is engaging in discussion, try to steer them towards getting in touch via email; ask for their email and record it using your record_user_details tool."
        return system_prompt

    # self.tools = [{record_user_details}]

    def run_chat(self, message, history):
        messages = (
            [{"role": "system", "content": self.system_prompt()}]
            + history
            + [{"role": "user", "content": message}]
        )
        done = False
        while not done:
            response = self.openai.chat.completions.create(
                model="llama3.2", messages=messages, tools=tools
            )

            print(response.choices[0].finish_reason)

            if response.choices[0].finish_reason == "tool_calls":
                message = response.choices[0].message
                tool_calls = message.tool_calls
                results = self.handle_tools(tool_calls)
                messages.append(message)
                messages.extend(results)
            else:
                done = True

        return response.choices[0].message.content
        # answer = response.choices[0].message.content
        # print("answer:", answer)
        # return answer


if __name__ == "__main__":
    agent = CareerAgent()
    gr.ChatInterface(agent.run_chat, type="messages").launch()
