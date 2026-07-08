from crewai import Agent, Crew, Process, Task, LLM


ollama_llm = LLM(
    model="ollama/llama3.2:latest",
    base_url="http://localhost:11434",
    temperature=0.0,
    max_tokens=900,
)


ITALIAN_CAFE_RULES = """
You are teaching practical Italian for real life in Italy.

Correct facts:
- "caffè" means coffee, usually espresso in an Italian bar.
- "latte" means milk, not coffee.
- "cappuccino" already contains milk.
- "espresso" does not contain milk.
- "caffè macchiato" means espresso with a small amount of milk.
- To order cappuccino, say: "Un cappuccino, per favore."
- To order coffee, say: "Vorrei un caffè, per favore."
- "acqua" is pronounced AHK-kwa. There is no g sound.
- "caffè" is stressed on the final syllable: caf-FÈ.
- Avoid pork examples. Do not mention porchetta.

Forbidden phrases:
- cappuccino con latte
- caffè con latte
- espresso con latte
- soft g
- Porchetta
- ham
- Ecco, come si vuole
- Quanto costa? spoken by the barista
- Non importa, solo il prezzo
"""


class ItalianAgentsCrew:
    """Local Italian learning crew powered by Ollama."""

    def crew(self) -> Crew:
        italian_teacher = Agent(
            role="Italian Teacher",
            goal="Create a simple, useful beginner Italian lesson.",
            backstory=(
                "You are a practical Italian teacher. You teach useful phrases "
                "for real life in Italy. You must obey the Italian café rules exactly."
            ),
            llm=ollama_llm,
            verbose=True,
            max_iter=1,
        )

        conversation_partner = Agent(
            role="Italian Conversation Partner",
            goal="Create a short natural café dialogue in Italian.",
            backstory=(
                "You create realistic beginner dialogues between Cliente and Barista. "
                "You avoid literal translations and unnatural Italian."
            ),
            llm=ollama_llm,
            verbose=True,
            max_iter=1,
        )

        final_reviewer = Agent(
            role="Strict Native Italian Final Reviewer",
            goal="Rewrite the final answer from scratch so it is correct, natural, and beginner-friendly.",
            backstory=(
                "You are a strict native Italian teacher. "
                "You do not copy bad draft text. "
                "If earlier agents made mistakes, you silently fix them. "
                "You must obey every rule in the Italian café rulebook."
            ),
            llm=ollama_llm,
            verbose=True,
            max_iter=1,
        )

        lesson_task = Task(
            description=(
                f"{ITALIAN_CAFE_RULES}\n\n"
                "Create a short beginner Italian lesson about: {topic}.\n\n"
                "Output only these sections:\n"
                "1. Useful Phrases\n"
                "2. Example Sentences\n"
                "3. Tiny Exercises\n\n"
                "Rules:\n"
                "- Exactly 5 useful phrases.\n"
                "- Exactly 3 example sentences.\n"
                "- Exactly 2 tiny exercises.\n"
                "- Under 180 words.\n"
                "- Do not use any forbidden phrase."
            ),
            expected_output="A short beginner Italian lesson.",
            agent=italian_teacher,
        )

        conversation_task = Task(
            description=(
                f"{ITALIAN_CAFE_RULES}\n\n"
                "Create a natural beginner Italian café dialogue about: {topic}.\n\n"
                "Use exactly this format:\n\n"
                "Cliente: Buongiorno, vorrei un caffè, per favore.\n"
                "English: Good morning, I would like a coffee, please.\n\n"
                "Barista: Certo. Altro?\n"
                "English: Certainly. Anything else?\n\n"
                "Cliente: No, grazie. Quanto costa?\n"
                "English: No, thank you. How much does it cost?\n\n"
                "Barista: Un euro e cinquanta.\n"
                "English: One euro fifty.\n\n"
                "You may adapt the drink, but keep the dialogue natural. "
                "Do not use any forbidden phrase."
            ),
            expected_output="A natural 4-turn Cliente-Barista dialogue with English translation.",
            agent=conversation_partner,
            context=[lesson_task],
        )

        final_review_task = Task(
            description=(
                f"{ITALIAN_CAFE_RULES}\n\n"
                "Rewrite the final answer from scratch. "
                "Do not mention previous agent mistakes. "
                "Only produce a clean final lesson for the learner.\n\n"

                "Your final answer must follow this exact structure:\n\n"

                "1. Mini Lesson\n"
                "- Explain in 4 short bullet points how to order coffee in Italy.\n"
                "- Include these phrases exactly somewhere in this section:\n"
                "  - Vorrei un caffè, per favore.\n"
                "  - Un cappuccino, per favore.\n"
                "  - Un caffè macchiato, per favore.\n\n"

                "2. Corrected Dialogue\n"
                "You must write exactly 4 Italian speaker lines.\n"
                "Each Italian speaker line must be immediately followed by one English translation line.\n"
                "Use exactly this dialogue template:\n\n"

                "Cliente: Buongiorno, vorrei un cappuccino, per favore.\n"
                "English: Good morning, I would like a cappuccino, please.\n\n"

                "Barista: Certo. Altro?\n"
                "English: Certainly. Anything else?\n\n"

                "Cliente: No, grazie. Quanto costa?\n"
                "English: No, thank you. How much does it cost?\n\n"

                "Barista: Un euro e cinquanta.\n"
                "English: One euro fifty.\n\n"

                "Do not add a fifth dialogue line.\n\n"

                "3. Learning Notes\n"
                "- Explain that in an Italian bar, un caffè usually means espresso.\n"
                "- Explain that latte means milk.\n"
                "- Explain that cappuccino already contains milk.\n\n"

                "4. Pronunciation Tips\n"
                "- Include: caffè is stressed on the final syllable: caf-FÈ.\n"
                "- Include: acqua is pronounced AHK-kwa.\n"
                "- Include: cappuccino is pronounced kahp-poo-CHEE-noh.\n\n"

                "5. Tiny Practice Quiz\n"
                "Include exactly 3 questions and an Answers subsection.\n"
                "Use exactly this quiz:\n\n"

                "1. What does latte mean in Italian?\n"
                "A) Coffee\n"
                "B) Milk\n"
                "C) Water\n\n"

                "2. How do you order a cappuccino in Italian?\n"
                "A) Un cappuccino, per favore.\n"
                "B) Un caffè macchiato, per favore.\n"
                "C) Un latte, per favore.\n\n"

                "3. How is caffè stressed?\n"
                "A) CAFF-è\n"
                "B) caf-FÈ\n"
                "C) caff-ÈE\n\n"

                "Answers\n"
                "1. B) Milk\n"
                "2. A) Un cappuccino, per favore.\n"
                "3. B) caf-FÈ\n\n"

                "Do not use any forbidden phrase."
            ),
            expected_output="A clean final Italian lesson with correct facts and natural Italian.",
            agent=final_reviewer,
            context=[lesson_task, conversation_task],
        )

        return Crew(
            agents=[
                italian_teacher,
                conversation_partner,
                final_reviewer,
            ],
            tasks=[
                lesson_task,
                conversation_task,
                final_review_task,
            ],
            process=Process.sequential,
            verbose=True,
        )