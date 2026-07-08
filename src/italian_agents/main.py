import argparse
import csv
import random
import os
import difflib
import string
from pathlib import Path
from datetime import datetime

os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"
os.environ["CREWAI_TELEMETRY_OPT_OUT"] = "true"

from crewai import Agent, Crew, Process, Task
from italian_agents.crew import ItalianAgentsCrew, ollama_llm

FORBIDDEN_PHRASES = [
    "cappuccino con latte",
    "caffè con latte",
    "espresso con latte",
    "soft g",
    "porchetta",
    "ham",
    "Ecco, come si vuole",
    "Quanto costa? spoken by the barista",
    "Non importa, solo il prezzo",
]


def validate_output(text: str) -> list[str]:
    problems = []
    lower_text = text.lower()

    required_sections = [
        "Mini Lesson",
        "Corrected Dialogue",
        "Learning Notes",
        "Pronunciation Tips",
        "Tiny Practice Quiz",
        "Answers",
    ]

    for section in required_sections:
        if section.lower() not in lower_text:
            problems.append(f"Missing required section: {section}")

    for phrase in FORBIDDEN_PHRASES:
        if phrase.lower() in lower_text:
            problems.append(f"Forbidden phrase found: {phrase}")

    if "un cappuccino, per favore" not in lower_text:
        problems.append("Missing correct cappuccino ordering phrase.")

    if "caf-fè" not in lower_text and "caf-FÈ" not in text:
        problems.append("Missing correct stress note for caffè: caf-FÈ.")

    if "ahk-kwa" not in lower_text:
        problems.append("Missing correct pronunciation note for acqua: AHK-kwa.")

    cliente_count = text.count("Cliente:")
    barista_count = text.count("Barista:")
    english_count = text.count("English:")

    if cliente_count != 2:
        problems.append(f"Dialogue should contain exactly 2 Cliente lines, found {cliente_count}.")

    if barista_count != 2:
        problems.append(f"Dialogue should contain exactly 2 Barista lines, found {barista_count}.")

    if english_count != 4:
        problems.append(f"Dialogue should contain exactly 4 English translation lines, found {english_count}.")

    if "Answers" not in text:
        problems.append("Quiz exists but has no Answers section.")

    if "1. B) Milk" not in text:
        problems.append("Missing correct answer for latte question.")

    if "2. A) Un cappuccino, per favore." not in text:
        problems.append("Missing correct answer for cappuccino question.")

    if "3. B) caf-FÈ" not in text and "3. B) caf-fè" not in lower_text:
        problems.append("Missing correct answer for caffè stress question.")

    return problems


def build_safe_fallback_lesson() -> str:
    return """**Mini Lesson**

- In an Italian bar, "un caffè" usually means an espresso.
- To order politely, say: "Vorrei un caffè, per favore."
- To order a cappuccino, say: "Un cappuccino, per favore."
- To order espresso with a little milk, say: "Un caffè macchiato, per favore."

**Corrected Dialogue**

Cliente: Buongiorno, vorrei un cappuccino, per favore.
English: Good morning, I would like a cappuccino, please.

Barista: Certo. Altro?
English: Certainly. Anything else?

Cliente: No, grazie. Quanto costa?
English: No, thank you. How much does it cost?

Barista: Un euro e cinquanta.
English: One euro fifty.

**Learning Notes**

- In an Italian bar, "un caffè" usually means espresso.
- "Latte" means milk, not coffee.
- Cappuccino already contains milk and foam.

**Pronunciation Tips**

- "Caffè" is stressed on the final syllable: caf-FÈ.
- "Acqua" is pronounced AHK-kwa.
- "Cappuccino" is pronounced kahp-poo-CHEE-noh.

**Tiny Practice Quiz**

1. What does latte mean in Italian?
A) Coffee
B) Milk
C) Water

2. How do you order a cappuccino in Italian?
A) Un cappuccino, per favore.
B) Un caffè macchiato, per favore.
C) Un latte, per favore.

3. How is caffè stressed?
A) CAFF-è
B) caf-FÈ
C) caff-ÈE

**Answers**

1. B) Milk
2. A) Un cappuccino, per favore.
3. B) caf-FÈ
"""


def save_approved_lesson(text: str) -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"italian_lesson_{timestamp}.md"

    output_path.write_text(text, encoding="utf-8")
    return output_path


def save_vocabulary_cards() -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"italian_vocabulary_{timestamp}.csv"

    cards = [
        {
            "italian": "un caffè",
            "english": "a coffee / an espresso in an Italian bar",
            "accepted_answers": "a coffee; coffee; espresso; an espresso; a coffee in an italian bar",
            "pronunciation": "oon kaf-FÈ",
            "example": "Vorrei un caffè, per favore.",
            "difficulty": "easy",
        },
        {
            "italian": "un cappuccino",
            "english": "a cappuccino",
            "accepted_answers": "cappuccino; a cappuccino",
            "pronunciation": "oon kahp-poo-CHEE-noh",
            "example": "Un cappuccino, per favore.",
            "difficulty": "easy",
        },
        {
            "italian": "un caffè macchiato",
            "english": "an espresso with a small amount of milk",
            "accepted_answers": (
                "espresso with a small amount of milk;"
                "an espresso with a little milk;"
                "espresso with a little milk;"
                "coffee with a small amount of milk;"
                "coffee with a little milk"
            ),
            "pronunciation": "oon kaf-FÈ mahk-KYAH-toh",
            "example": "Un caffè macchiato, per favore.",
            "difficulty": "medium",
        },
        {
            "italian": "latte",
            "english": "milk",
            "accepted_answers": "milk",
            "pronunciation": "LAHT-teh",
            "example": "Latte significa milk, non coffee.",
            "difficulty": "easy",
        },
        {
            "italian": "acqua",
            "english": "water",
            "accepted_answers": "water",
            "pronunciation": "AHK-kwa",
            "example": "Acqua, per favore.",
            "difficulty": "easy",
        },
        {
            "italian": "quanto costa?",
            "english": "how much does it cost?",
            "accepted_answers": (
                "how much does it cost;"
                "how much does it cost?;"
                "how much it cost;"
                "how much is it;"
                "how much"
            ),
            "pronunciation": "KWAN-toh KOH-stah",
            "example": "Quanto costa?",
            "difficulty": "easy",
        },
    ]

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "italian",
                "english",
                "accepted_answers",
                "pronunciation",
                "example",
                "difficulty",
            ],
                        )
        writer.writeheader()
        writer.writerows(cards)

    return output_path


def find_latest_vocabulary_file() -> Path | None:
    output_dir = Path("outputs")

    if not output_dir.exists():
        return None

    files = sorted(
        output_dir.glob("italian_vocabulary_*.csv"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )

    if not files:
        return None

    return files[0]


def load_vocabulary_cards(path: Path) -> list[dict]:
    with path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        return list(reader)

def normalize_answer(text: str) -> str:
    text = text.lower().strip()

    # Remove punctuation
    text = text.translate(str.maketrans("", "", string.punctuation))

    # Normalize common spelling variants / accents
    replacements = {
        "cappucino": "cappuccino",
        "cafe": "caffè",
        "caffe": "caffè",
        "expresso": "espresso",
    }

    for wrong, right in replacements.items():
        text = text.replace(wrong, right)

    # Normalize spaces
    text = " ".join(text.split())

    return text


def get_accepted_answers(card: dict) -> list[str]:
    answers = [card.get("english", "")]

    aliases = card.get("accepted_answers", "")
    if aliases:
        answers.extend([item.strip() for item in aliases.split(";") if item.strip()])

    return answers


def is_answer_correct(user_answer: str, card: dict) -> tuple[bool, str]:
    user = normalize_answer(user_answer)
    accepted_answers = get_accepted_answers(card)

    for answer in accepted_answers:
        expected = normalize_answer(answer)

        if not user or not expected:
            continue

        # Exact match
        if user == expected:
            return True, answer

        # User answer is contained in expected answer
        if user in expected:
            return True, answer

        # Expected answer is contained in user answer
        if expected in user:
            return True, answer

        # Typo-tolerant match
        similarity = difflib.SequenceMatcher(None, user, expected).ratio()
        if similarity >= 0.84:
            return True, answer

    return False, accepted_answers[0]


def get_progress_path() -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)
    return output_dir / "italian_progress.csv"


def load_progress() -> dict:
    progress_path = get_progress_path()

    if not progress_path.exists():
        return {}

    progress = {}

    with progress_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            italian = row["italian"]

            attempts = int(row.get("attempts", 0))
            correct = int(row.get("correct", 0))
            wrong = int(row.get("wrong", 0))

            progress[italian] = {
                "italian": italian,
                "attempts": attempts,
                "correct": correct,
                "wrong": wrong,
                "accuracy": float(row.get("accuracy", 0.0)),
                "last_reviewed": row.get("last_reviewed", ""),
            }

    return progress


def save_progress(progress: dict) -> Path:
    progress_path = get_progress_path()

    with progress_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "italian",
                "attempts",
                "correct",
                "wrong",
                "accuracy",
                "last_reviewed",
            ],
        )

        writer.writeheader()

        for italian in sorted(progress.keys()):
            item = progress[italian]
            writer.writerow(item)

    return progress_path


def update_card_progress(progress: dict, italian: str, was_correct: bool) -> dict:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if italian not in progress:
        progress[italian] = {
            "italian": italian,
            "attempts": 0,
            "correct": 0,
            "wrong": 0,
            "accuracy": 0.0,
            "last_reviewed": "",
        }

    item = progress[italian]

    item["attempts"] += 1

    if was_correct:
        item["correct"] += 1
    else:
        item["wrong"] += 1

    item["accuracy"] = round(item["correct"] / item["attempts"], 3)
    item["last_reviewed"] = now

    return progress


def card_priority_score(card: dict, progress: dict) -> float:
    italian = card["italian"]

    if italian not in progress:
        return 999.0

    item = progress[italian]

    attempts = item["attempts"]
    wrong = item["wrong"]
    accuracy = item["accuracy"]

    # Higher score = review earlier
    # New cards first, then weak cards.
    if attempts == 0:
        return 999.0

    return wrong + (1.0 - accuracy)


def sort_cards_for_review(cards: list[dict], progress: dict) -> list[dict]:
    return sorted(
        cards,
        key=lambda card: card_priority_score(card, progress),
        reverse=True,
    )


def show_progress_summary(progress: dict):
    if not progress:
        print("No progress yet.")
        return

    items = list(progress.values())

    total_cards = len(items)
    total_attempts = sum(item["attempts"] for item in items)
    total_correct = sum(item["correct"] for item in items)
    total_wrong = sum(item["wrong"] for item in items)

    overall_accuracy = 0.0
    if total_attempts > 0:
        overall_accuracy = round(total_correct / total_attempts, 3)

    weakest = sorted(
        items,
        key=lambda item: (item["accuracy"], -item["wrong"]),
    )[:5]

    print("\n====================")
    print("PROGRESS SUMMARY")
    print("====================\n")

    print(f"Cards studied: {total_cards}")
    print(f"Total attempts: {total_attempts}")
    print(f"Correct: {total_correct}")
    print(f"Wrong: {total_wrong}")
    print(f"Overall accuracy: {overall_accuracy * 100:.1f}%")

    print("\nWeakest cards:")
    for item in weakest:
        print(
            f"- {item['italian']} | "
            f"accuracy: {item['accuracy'] * 100:.1f}% | "
            f"wrong: {item['wrong']} | "
            f"attempts: {item['attempts']}"
        )

def save_conversation_practice(user_reply: str, correction: str) -> Path:
    output_dir = Path("outputs")
    output_dir.mkdir(exist_ok=True)

    log_path = output_dir / "italian_conversation_log.md"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    entry = f"""
## Practice Session - {timestamp}

### Scenario
You are in an Italian café. The barista says:
"Ciao! Cosa desidera?"

### Your Reply
{user_reply}

### Correction
{correction}

---
"""

    with log_path.open("a", encoding="utf-8") as file:
        file.write(entry)

    return log_path

def correct_italian_reply(user_reply: str) -> str:
    correction_agent = Agent(
        role="Italian Conversation Corrector",
        goal="Correct the user's Italian reply and make it natural for real-life conversation in Italy.",
        backstory=(
            "You are a friendly but precise Italian teacher. "
            "You correct beginner Italian mistakes simply. "
            "You explain in English. "
            "You avoid overwhelming the learner."
        ),
        llm=ollama_llm,
        verbose=True,
        max_iter=1,
    )

    correction_task = Task(
        description=(
            "The user is practicing this café scenario:\n\n"
            "Barista: Ciao! Cosa desidera?\n"
            "English: Hi! What would you like?\n\n"
            f"The user's Italian reply is:\n{user_reply}\n\n"
            "Correct the reply.\n\n"
            "Use exactly this format:\n\n"
            "1. Your Sentence\n"
            "- Repeat the user's sentence.\n\n"
            "2. Corrected Italian\n"
            "- Give one corrected version.\n\n"
            "3. English Meaning\n"
            "- Translate the corrected version into English.\n\n"
            "4. Simple Explanation\n"
            "- Explain the correction in 2-4 short bullet points.\n\n"
            "5. Natural Reply\n"
            "- Give one natural sentence an Italian customer would say.\n\n"
            "Important rules:\n"
            "- Keep it beginner-friendly.\n"
            "- Do not invent a long dialogue.\n"
            "- Do not use pork examples.\n"
            "- If the user's sentence is already correct, say it is correct and give a slightly more natural version."
        ),
        expected_output="A beginner-friendly correction of the user's Italian café reply.",
        agent=correction_agent,
    )

    crew = Crew(
        agents=[correction_agent],
        tasks=[correction_task],
        process=Process.sequential,
        verbose=True,
    )

    result = crew.kickoff()
    return str(result)


def review_mode():
    vocab_path = find_latest_vocabulary_file()

    if vocab_path is None:
        print("No vocabulary CSV found. Run lesson mode first:")
        print("uv run python -m italian_agents.main --mode lesson")
        return

    cards = load_vocabulary_cards(vocab_path)

    if not cards:
        print(f"Vocabulary file is empty: {vocab_path}")
        return

    progress = load_progress()
    cards = sort_cards_for_review(cards, progress)

    print("\n====================")
    print("ITALIAN VOCAB REVIEW")
    print("====================\n")
    print(f"Loaded vocabulary from: {vocab_path}")
    print(f"Progress file: {get_progress_path()}")
    print("Type your answer in English. Press Enter after each answer.\n")

    session_total = 0
    session_correct = 0

    for card in cards:
        session_total += 1

        print("--------------------")
        print(f"Italian: {card['italian']}")

        user_answer = input("Meaning: ").strip()

        is_correct, matched_answer = is_answer_correct(user_answer, card)

        if is_correct:
            print("Correct.")
            session_correct += 1
        else:
            print("Not quite.")
            print(f"Correct meaning: {card['english']}")

        progress = update_card_progress(
            progress=progress,
            italian=card["italian"],
            was_correct=is_correct,
        )

        print(f"Pronunciation: {card['pronunciation']}")
        print(f"Example: {card['example']}\n")

    progress_path = save_progress(progress)

    print("====================")
    print("REVIEW SUMMARY")
    print("====================")
    print(f"Session score: {session_correct}/{session_total}")
    print(f"Progress saved to: {progress_path}")

    show_progress_summary(progress)


def lesson_mode():
    inputs = {
        "topic": "ordering coffee in an Italian café"
    }

    result = ItalianAgentsCrew().crew().kickoff(inputs=inputs)
    final_text = str(result)

    print("\n\n====================")
    print("FINAL RESULT")
    print("====================\n")
    print(final_text)

    problems = validate_output(final_text)

    print("\n\n====================")
    print("QUALITY CHECK")
    print("====================\n")

    if not problems:
        print("PASSED: No obvious forbidden mistakes found.")
        approved_text = final_text
    else:
        print("FAILED: The output still contains problems:\n")
        for problem in problems:
            print(f"- {problem}")

        safe_text = build_safe_fallback_lesson()
        safe_problems = validate_output(safe_text)

        print("\n\n====================")
        print("SAFE FALLBACK RESULT")
        print("====================\n")
        print(safe_text)

        print("\n\n====================")
        print("SAFE FALLBACK QUALITY CHECK")
        print("====================\n")

        if not safe_problems:
            print("PASSED: Safe fallback passed all checks.")
            approved_text = safe_text
        else:
            print("FAILED: Safe fallback still has problems:")
            for problem in safe_problems:
                print(f"- {problem}")
            return

    saved_path = save_approved_lesson(approved_text)
    vocab_path = save_vocabulary_cards()

    print("\n\n====================")
    print("SAVED APPROVED LESSON")
    print("====================\n")
    print(f"Saved to: {saved_path}")
    print(f"Vocabulary saved to: {vocab_path}")


def main():
    parser = argparse.ArgumentParser(description="Local Italian learning agent")
    parser.add_argument(
        "--mode",
        choices=["lesson", "review", "progress", "conversation"],
        default="lesson",
        help="Choose lesson generation or vocabulary review.",
    )

    args = parser.parse_args()

    if args.mode == "lesson":
        lesson_mode()
    elif args.mode == "review":
        review_mode()
    elif args.mode == "progress":
        progress = load_progress()
        show_progress_summary(progress)
    elif args.mode == "conversation":
        conversation_mode()

def conversation_mode():
    print("\n====================")
    print("ITALIAN CONVERSATION PRACTICE")
    print("====================\n")

    print("Scenario:")
    print("You are in an Italian café.")
    print()
    print("Barista: Ciao! Cosa desidera?")
    print("English: Hi! What would you like?")
    print()

    print("Reply in Italian.")
    print("Example: Vorrei un cappuccino, per favore.")
    print()

    user_reply = input("Your Italian reply: ").strip()

    if not user_reply:
        print("No reply entered. Conversation practice cancelled.")
        return

    correction = correct_italian_reply(user_reply)

    print("\n====================")
    print("CORRECTION")
    print("====================\n")
    print(correction)

    log_path = save_conversation_practice(user_reply, correction)

    print("\n====================")
    print("SAVED CONVERSATION PRACTICE")
    print("====================\n")
    print(f"Saved to: {log_path}")
if __name__ == "__main__":
    main()