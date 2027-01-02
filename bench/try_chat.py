"""Ask a real model through the service, and see whether the details come back in the answer.

Needs Ollama and the names extra: python bench/try_chat.py qwen3:4b-instruct
Every person, number and address is made up.
"""

import json
import sys
import time
from difflib import SequenceMatcher

from fastapi.testclient import TestClient

from mask_before_send.service.app import create_app
from mask_before_send.service.model import Ollama

# What to ask, and the details a useful answer has to contain.
ASKS = [
    (
        "English",
        "Write a short, polite reminder to Ayesha Khan that her rent is due on Friday. "
        "She can call me on 0300-0000000.",
        ["Ayesha Khan", "0300-0000000"],
    ),
    (
        "English",
        "Rewrite this in one clear sentence: customer Bilal Ahmed, CNIC 35202-0000000-0, says his "
        "card was charged twice, he wants the money back.",
        ["Bilal Ahmed", "35202-0000000-0"],
    ),
    (
        "English",
        "List the people and their phone numbers as a table: Sana Tariq 0301-0000000, "
        "Hamza Malik 0302-0000000, Nida Raza 0303-0000000.",
        ["Sana Tariq", "0301-0000000", "Hamza Malik", "0302-0000000", "Nida Raza", "0303-0000000"],
    ),
    (
        "English",
        "Who should I call first, and on what number? Usman Ali (0304-0000000) has a broken "
        "boiler. Hira Shah (0305-0000000) wants to change her address next month.",
        ["Usman Ali", "0304-0000000"],
    ),
    (
        "Roman Urdu",
        "Ayesha Khan ko ek chhota sa message likh do ke kiraya Friday tak de dein. "
        "Mera number 0300-0000000 hai, woh bhi likh dena.",
        ["Ayesha Khan", "0300-0000000"],
    ),
    (
        "Roman Urdu",
        "Is ko ek jumlay mein likho: Bilal Ahmed, CNIC 35202-0000000-0, keh rahe hain ke paise "
        "do dafa kat gaye aur unhein wapas chahiye.",
        ["Bilal Ahmed", "35202-0000000-0"],
    ),
    (
        "Roman Urdu",
        "Pehle kis ko call karoon aur kis number par? Usman Ali (0304-0000000) ke ghar mein gas "
        "leak hai. Hira Shah (0305-0000000) ko agle mahine address badalna hai.",
        ["Usman Ali", "0304-0000000"],
    ),
    (
        "Urdu",
        "عائشہ خان کو ایک مختصر پیغام لکھیں کہ کرایہ جمعے تک دے دیں۔ "
        "میرا نمبر 0300-0000000 بھی لکھیں۔",
        ["عائشہ خان", "0300-0000000"],
    ),
    (
        "Urdu",
        "اسے ایک جملے میں لکھیں: بلال احمد، شناختی کارڈ 35202-0000000-0، کہتے ہیں کہ پیسے دو بار "
        "کٹ گئے اور انہیں واپس چاہئیں۔",
        ["بلال احمد", "35202-0000000-0"],
    ),
    (
        "Urdu",
        "پہلے کس کو فون کروں اور کس نمبر پر؟ عثمان علی (0304-0000000) کے گھر گیس لیک ہے۔ "
        "حرا شاہ (0305-0000000) کو اگلے مہینے پتہ بدلنا ہے۔",
        ["عثمان علی", "0304-0000000"],
    ),
]


def main(model: str) -> None:
    app = create_app("t", 8765, Ollama("http://127.0.0.1:11434", model, 600))
    wanted_in_all = back_in_all = repeated = 0
    print(f"## {model}\n")
    with TestClient(
        app, base_url="http://127.0.0.1:8765", headers={"Authorization": "Bearer t"}
    ) as client:
        for language, text, wanted in ASKS:
            hidden = client.post("/mask", json={"text": text}).raise_for_status().json()
            left = [detail for detail in wanted if detail in hidden["text"]]
            began = time.monotonic()
            response = client.post("/chat", json={"session": hidden["session"]}).raise_for_status()
            took = time.monotonic() - began
            lines = [json.loads(line) for line in response.text.splitlines()]
            answer = "".join(line.get("text", "") for line in lines)
            back = [detail for detail in wanted if detail in answer]
            wanted_in_all += len(wanted)
            back_in_all += len(back)
            print(f"### {language}: {len(back)} of {len(wanted)} back, {took:.0f} s\n")
            print(f"Sent:\n\n```\n{hidden['text']}\n```\n\nShown:\n\n```\n{answer}\n```\n")
            if left:
                print(f"**Not hidden:** {left}\n")
            # Repeating the question brings every detail back without being an answer.
            if SequenceMatcher(None, text, answer, autojunk=False).ratio() > 0.9:
                repeated += 1
                print("**Only repeated the question.**\n")
            if "[" in answer:
                print("**Brackets left in the answer.**\n")
            if "error" in lines[-1]:
                print(f"**Ended with {lines[-1]['error']}.**\n")
    print(
        f"**{model}: {back_in_all} of {wanted_in_all} details came back. "
        f"{repeated} of {len(ASKS)} answers only repeated the question.**\n"
    )
    if back_in_all == 0:
        sys.exit("nothing came back")


if __name__ == "__main__":
    main(sys.argv[1])
