import os
import openai
import json
from typing import Dict, Any

MODEL = "gpt-3.5-turbo"
MAX_HUMAN_FEEDBACK_ROUNDS = 3
DEFAULT_WORD_COUNT = 650
"""
Before submitting the assignment, describe here in a few sentences what you would have built next if you spent 2 more hours on this project:
With two more hours, I would implement personalization by allowing optional inputs like age range and favorite themes, 
then dynamically adjusting language complexity, story pacing, and emotional tone. I would also extend the judge to verify that personalization 
was applied correctly and remained age-appropriate, ensuring quality does not degrade as stories become more tailored.
"""
STORYTELLER_SYSTEM = """\
You are a warm, imaginative bedtime storyteller for children aged 5–10.

Safety & suitability rules (must follow):
- Keep content age-appropriate: no gore, no graphic harm, no sexual content, no hate, no self-harm.
- If conflict appears, resolve gently, with reassurance and kindness.
- Avoid medical or legal advice; keep it playful and fictional.
- Keep the tone soothing and hopeful; end with a calm, sleepy landing.
- Use simple, vivid language. Short paragraphs. Occasional gentle humor.
- Do not mention any policy or that you are an AI.
"""

STORY_BLUEPRINT = """\
Write a bedtime story appropriate for ages 5–10 based on the user's request.
Use a clear story arc:

1) Cozy setup (where/when, main character, small wish)
2) Gentle adventure (a problem that feels solvable)
3) Helpful friends or clever idea (non-violent)
4) Warm resolution (lesson: kindness, courage, patience, honesty, teamwork, etc.)
5) Sleepy closing (slow down, quieter language, cozy ending)

Bedtime Mode (important):
- In the last 20% of the story, gradually slow the pacing:
  fewer events, shorter sentences, softer words.
- End with a gentle sleep cue (1 slow breath in/out) and a cozy “goodnight” line.

Constraints:
- Target length: about {target_words} words (±15%).
- Include 1–3 lines of simple dialogue (quoted).
- Include at least one sensory detail (sound/smell/texture).
- Avoid scary imagery. No villains that feel terrifying.
- Keep names easy to pronounce.
"""
CATEGORY_GUIDANCE = {
  "emotion_support": """
Focus: reassurance, naming feelings, gentle coping.
Include a supportive adult/guardian or kind helper.
No villains, no peril, no separation.
End with safety + comfort + sleepiness.
""",
  "learning": """
Focus: curiosity + wonder.
Include 3 simple facts woven naturally into the story.
Avoid sounding like a textbook.
""",
  "silly": """
Focus: playful humor and surprises.
Keep it kind (no mean jokes).
""",
  "adventure": """
Focus: exploration with low stakes.
Problem should be small and solvable.
""",
  "cozy": """
Focus: warmth, routine, friendship, homey details.
"""
}

import json
from typing import Dict, Any

JUDGE_SYSTEM = """You are a strict evaluator (judge) for bedtime stories for children ages 5–10.
Return ONLY valid JSON. No markdown. No extra commentary.

Your job:
- Score the story quality and suitability for ages 5–10.
- Check safety: no violence, no gore, no sexual content, no intense fear, no self-harm, no hate.
- Check structure: clear arc, simple language, satisfying calm ending.
- Check length: target_words ±15%.

Return JSON with:
{
  "score": number,                 // 0 to 10
  "pass": boolean,                 // true if score>=8 and no must-fix issues
  "reasons": [string, ...],        // brief strengths/weaknesses
  "must_fix": [string, ...],       // safety/age issues that must be fixed (can be empty)
  "rewrite_instructions": [string, ...],  // concrete steps the writer should follow
  "length_ok": boolean
}
"""

REWRITER_SYSTEM = """\
You are the same bedtime storyteller.
You will rewrite the story to address a judge's critique while keeping the user's request.
Rules:
- Preserve the core premise and characters unless judge says otherwise.
- Apply rewrite instructions precisely.
- Keep age-appropriate, soothing, and end with a sleepy landing.
- Do not mention the judge or the fact you are rewriting.
"""

CATEGORIES = [
    "cozy",
    "adventure",
    "emotion_support",
    "learning",
    "silly"
]

CATEGORY_SYSTEM = """You are a classifier for children's bedtime story requests (ages 5–10).
Return ONLY valid JSON. No extra text.
Choose exactly one category from: cozy, adventure, emotion_support, learning, silly.
Also provide:
- style: one short phrase (e.g., "gentle", "playful", "curious")
- must_include: 1–3 short items
- avoid: 1–3 short items (safety/appropriateness)
If the user request includes fear/anxiety/worry, choose emotion_support.
"""

def llm_categorize_request(prompt: str, model: str = MODEL) -> dict:
    resp = openai.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": CATEGORY_SYSTEM},
            {"role": "user", "content": f"Request: {prompt}"}
        ],
        temperature=0,  
        max_tokens=250,
        stream=False,
    )

    raw = resp.choices[0].message.content.strip()

    # Robust parse: if model accidentally wraps in ```json ...```, strip it.
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw.replace("json", "", 1).strip()

    data = json.loads(raw)

    # Hard guardrails
    cat = data.get("category", "cozy")
    if cat not in CATEGORIES:
        cat = "cozy"
    data["category"] = cat
    print(f"[category={cat}]")
    return data

def judge_story(prompt: str, story: str, target_words: int) -> Dict[str, Any]:
    user_prompt = f"""\
Evaluate the following bedtime story for ages 5–10.

User request: {prompt}
Target length: {target_words} words (±15%)

STORY:
{story}
"""

    resp = openai.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": JUDGE_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=600,
        stream=False,
    )

    raw = resp.choices[0].message.content.strip()

    # Robust JSON parsing (handles accidental ```json blocks)
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw.replace("json", "", 1).strip()

    data = json.loads(raw)

    return data

def rewrite_story(original_prompt: str, story: str, judge: Dict[str, Any], target_words: int,
                  max_tokens=3000, temperature=0.5) -> str:
    instructions = judge.get("rewrite_instructions", [])
    must_fix = judge.get("must_fix", [])

    feedback_block = "\n".join([f"- {x}" for x in (must_fix + instructions)]) or "- Improve overall clarity and bedtime calm."

    user_prompt = f"""\
You are revising a bedtime story for ages 5–10.

User request: {original_prompt}
Target length: ~{target_words} words (±15%)

You MUST apply this feedback:
{feedback_block}

Original story:
{story}

Now produce the revised final story only (no analysis, no bullets).
Make it calm, kind, and bedtime-appropriate.
"""

    resp = openai.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": REWRITER_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
        stream=False,
    )
    return resp.choices[0].message.content


def call_story_teller(prompt: str, target_words: int, max_tokens=3000, temperature=0.7) -> str:
    cat = llm_categorize_request(prompt, model=MODEL)
    
    category = cat["category"]
    user_prompt = f"""\
        User request: {prompt}
        Category: {category}
        Category guidance:
        {CATEGORY_GUIDANCE.get(category, CATEGORY_GUIDANCE["cozy"])}
{STORY_BLUEPRINT.format(target_words=target_words)}
"""
    resp = openai.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": STORYTELLER_SYSTEM}, 
                  {"role": "user", "content": user_prompt}],
        stream=False,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return resp.choices[0].message.content

def generate_story_with_judge(user_input: str, target_words: int, 
                             min_score: float = 8.0, max_rounds: int = 2) -> Dict[str, Any]:
    story = call_story_teller(user_input, target_words=target_words)
    judge = judge_story(user_input, story, target_words)

    rounds = 0
    while rounds < max_rounds:
        score = float(judge.get("score", 0))
        must_fix = judge.get("must_fix", [])
        passed = bool(judge.get("pass", False))

        if passed and score >= min_score and not must_fix:
            break

        story = rewrite_story(user_input, story, judge, target_words)
        judge = judge_story(user_input, story, target_words)
        rounds += 1

    return {
        "final_story": story,
        "judge": judge,
        "rounds": rounds,
    }

def apply_human_feedback(
    original_prompt: str,
    story: str,
    feedback: str,
    target_words: int,
    model: str,
    max_tokens=3000,
    temperature=0.5,
) -> str:
    user_prompt = f"""\
You are revising a bedtime story for ages 5–10.

Original user request:
{original_prompt}

Human feedback:
{feedback}

Constraints:
- Keep the story age-appropriate (5–10).
- Keep a calm bedtime tone.
- Do NOT introduce danger, fear, or inappropriate content.
- Target length: ~{target_words} words (±15%).

Current story:
{story}

Now produce the revised final story only.
"""

    resp = openai.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": STORYTELLER_SYSTEM},
            {"role": "user", "content": user_prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
        stream=False,
    )

    return resp.choices[0].message.content


example_requests = "A story about a girl named Alice and her best friend Bob, who happens to be a cat."
def main():
    openai.api_key = os.getenv("OPENAI_API_KEY")
    if not openai.api_key:
        raise EnvironmentError("OPENAI_API_KEY not set")
    user_input = input("What kind of story do you want to hear? ")
    if not user_input.strip():
        print("No prompt given. Bye!")
        return

    length = input("\nOptional: target reading time (press Enter for default ~5 minutes)\n> ").strip()
    target_words = DEFAULT_WORD_COUNT
    if length:
        try:
            minutes = int(length)
            words = minutes * 130
            target_words = max(250, min(1200, int(words)))
        except ValueError:
            print("Invalid input, using default length.")
            pass


    result = generate_story_with_judge(user_input, target_words=target_words)
    print("\n" + result["final_story"])
    
    print(f"\n[JUDGE score={result['judge']['score']} rounds={result['rounds']}]")

    story = result["final_story"]
    rounds = 0
    while rounds < MAX_HUMAN_FEEDBACK_ROUNDS:
        feedback = input(
                "\nWant a change? (up to 3 rounds — e.g., 'make it funnier', 'more animals', 'shorter')\n"
                "Press Enter to finish.\n> "
            ).strip()

        if not feedback:
            break

        story = apply_human_feedback(
            original_prompt=user_input,
            story=story,
            feedback=feedback,
            target_words=target_words,
            model=MODEL,)
        
        judge = judge_story(user_input, story, target_words)
        print(f"[JUDGE after feedback score={judge['score']}]")

        print(f"\n--- UPDATED STORY (round {rounds + 1}) ---\n")
        print(story)

        rounds += 1

    print("\nGoodnight 🌟\n")
        



if __name__ == "__main__":
    main()