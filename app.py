import os
import requests
from flask import Flask, request
from google import genai
from google.genai import types
from duckduckgo_search import DDGS

app = Flask(__name__)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = os.environ.get("PHONE_NUMBER_ID")
VERIFY_TOKEN = "my_secret_verify_token_123"

client = genai.Client(api_key=GEMINI_API_KEY)

chat_histories = {}

def search_web(query: str) -> str:
    try:
        results = DDGS().text(query, max_results=4)
        if not results:
            return "لم يتم العثور على نتائج."
        formatted = "\n".join([f"- {r['title']}: {r['body']}" for r in results])
        return formatted
    except Exception as e:
        return f"حدث خطأ أثناء البحث: {str(e)}"

def send_whatsapp_message(to_number: str, text: str):
    url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }
    data = {
        "messaging_product": "whatsapp",
        "to": to_number,
        "type": "text",
        "text": {"body": text}
    }
    requests.post(url, headers=headers, json=data)

@app.route("/webhook", methods=["GET"])
def verify_webhook():
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if mode == "subscribe" and token == VERIFY_TOKEN:
        return challenge, 200
    return "Forbidden", 403

@app.route("/webhook", methods=["POST"])
def receive_message():
    body = request.get_json()
    try:
        entry = body["entry"][0]["changes"][0]["value"]
        if "messages" in entry:
            message = entry["messages"][0]
            sender_number = message["from"]
            
            if message["type"] == "text":
                user_text = message["text"]["body"]
                
                if sender_number not in chat_histories:
                    chat_histories[sender_number] = []
                
                chat_histories[sender_number].append(
                    types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
                )
                
                recent_history = chat_histories[sender_number][-10:]
                
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=recent_history,
                    config=types.GenerateContentConfig(
                        system_instruction="أنت وكيل ذكاء اصطناعي شخصي فائق الذكاء على واتساب. أجب بدقة واختصار ووضوح باللغة العربية. استخدم أداة البحث في الإنترنت متى ما احتجت لمعلومات حديثة أو دقيقة.",
                        tools=[search_web],
                        temperature=0.7
                    )
                )
                
                reply_text = response.text
                chat_histories[sender_number].append(
                    types.Content(role="model", parts=[types.Part.from_text(text=reply_text)])
                )
                
                send_whatsapp_message(sender_number, reply_text)
    except Exception as e:
        print("Error:", e)
    return "OK", 200

@app.route("/", methods=["GET"])
def home():
    return "WhatsApp AI Agent is Running!", 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
