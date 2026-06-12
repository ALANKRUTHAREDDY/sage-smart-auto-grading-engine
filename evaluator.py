"""
evaluator.py  —  SAGE Part A + Part B
Exam Structure:
- Part A: 10 VSAQs (Q1-Q10 on answer sheet), 1 mark each → 10 marks
- Part B: 5 units x 2 questions each (Q11-Q20 on answer sheet), attempt 1 per unit
          Each question = 10 marks → 5 x 10 = 50 marks
- Total = 60 marks

Supports multiple Gemini API keys via GEMINI_API_KEY_1, GEMINI_API_KEY_2, ... in .env
Falls back to GEMINI_API_KEY if no numbered keys are found.
On 429 rate limit, automatically rotates to the next key with a short wait.
"""

import json
import re
import os
import time
import google.generativeai as genai


# ─────────────────────────────────────────────────────────────
# API Key Rotator
# ─────────────────────────────────────────────────────────────
class GeminiRotator:
    """
    Rotates through multiple Gemini API keys.
    Add keys to .env as:
        GEMINI_API_KEY_1=AIza...
        GEMINI_API_KEY_2=AIza...
        GEMINI_API_KEY_3=AIza...
    Falls back to GEMINI_API_KEY if no numbered keys found.
    """
    def __init__(self, primary_key: str):
        self.keys = self._load_keys(primary_key)
        self.index = 0
        print(f"🔑 Loaded {len(self.keys)} API key(s) for rotation.")

    def _load_keys(self, primary_key: str) -> list:
        keys = []
        # Load GEMINI_API_KEY_1, _2, _3 ... up to 10
        for i in range(1, 11):
            k = os.getenv(f"GEMINI_API_KEY_{i}", "").strip()
            if k:
                keys.append(k)
        # Fallback: use primary key (GEMINI_API_KEY or whatever was passed in)
        if not keys and primary_key:
            keys.append(primary_key)
        # Also add primary if numbered keys exist but primary is different
        elif primary_key and primary_key not in keys:
            keys.insert(0, primary_key)
        return keys

    def current_key(self) -> str:
        return self.keys[self.index % len(self.keys)]

    def rotate(self):
        self.index = (self.index + 1) % len(self.keys)
        print(f"🔄 Rotated to API key #{self.index + 1}")

    def get_model(self) -> genai.GenerativeModel:
        genai.configure(api_key=self.current_key())
        return genai.GenerativeModel("models/gemini-2.5-flash")

    def generate_with_retry(self, prompt: str, max_retries: int = None) -> str:
        """
        Call Gemini with automatic key rotation on 429.
        Tries every key once per round, waits retry_delay between rounds.
        max_retries defaults to len(keys) * 3 rounds.
        """
        if max_retries is None:
            max_retries = len(self.keys) * 3

        last_error = None
        for attempt in range(max_retries):
            try:
                model = self.get_model()
                response = model.generate_content(prompt)
                return response.text.strip()
            except Exception as e:
                err_str = str(e)
                last_error = e

                if "429" in err_str or "quota" in err_str.lower() or "rate" in err_str.lower():
                    # Extract retry delay if present
                    delay_match = re.search(r'retry.*?(\d+)\s*s', err_str, re.IGNORECASE)
                    wait = int(delay_match.group(1)) if delay_match else 10

                    # Rotate to next key first
                    self.rotate()

                    # If we've tried all keys, wait before next round
                    if (attempt + 1) % len(self.keys) == 0:
                        print(f"⏳ All keys exhausted. Waiting {wait}s before retrying...")
                        time.sleep(wait)
                    else:
                        # Short pause before trying next key
                        print(f"⏳ Rate limited. Trying next key in 2s...")
                        time.sleep(2)
                else:
                    # Non-quota error — don't retry
                    raise e

        raise Exception(f"All {max_retries} attempts failed. Last error: {last_error}")


# ─────────────────────────────────────────────────────────────
# Evaluator
# ─────────────────────────────────────────────────────────────
class Evaluator:
    def __init__(self, api_key: str):
        self.rotator = GeminiRotator(primary_key=api_key)

    def load_answer_key(self, answer_key_path: str) -> dict:
        with open(answer_key_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def split_questions(self, full_text: str) -> dict:
        """
        Extract answers from OCR text.
        Separates Part A (Q1-Q10, 1 mark each) from Part B (Q11-Q20, 10 marks each).
        Returns dict with keys 'part_a' and 'part_b', each mapping normalized Q1-Q10 keys.
        """
        text = full_text
        text = re.sub(r'\bQl\b', 'Q1', text)
        text = re.sub(r'\bO(\d+)\b', r'Q\1', text)

        pattern = r"(Q\d{1,2})\b\.?\s*(.*?)(?=Q\d{1,2}\b\.?\s|\Z)"
        matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)

        raw_answers = {}
        for q_num, answer in matches:
            raw_answers[q_num.upper()] = answer.strip()

        part_a = {}
        part_b = {}

        for q, ans in raw_answers.items():
            num = int(re.search(r'\d+', q).group())
            if 1 <= num <= 10:
                part_a[f"Q{num}"] = ans
            elif 11 <= num <= 20:
                part_b[f"Q{num - 10}"] = ans

        print(f"   Part A keys found: {list(part_a.keys())}")
        print(f"   Part B keys found (normalized): {list(part_b.keys())}")
        return {"part_a": part_a, "part_b": part_b}

    def _parse_key_entry(self, q_key):
        """Handle both plain string and dict formats in answer key."""
        if isinstance(q_key, str):
            return q_key, []
        return q_key.get("answer", ""), q_key.get("keywords", [])

    # ─────────────────────────────────────────────────────────────
    # Part A grading — 10 VSAQs, 1 mark each
    # ─────────────────────────────────────────────────────────────
    def grade_part_a(self, student_answers: dict, answer_key: dict) -> list:
        results = []
        part_a_key = answer_key.get("part_a", {})

        for i in range(1, 11):
            q = f"Q{i}"
            student_ans = student_answers.get(q, "").strip()
            correct_ans, keywords = self._parse_key_entry(part_a_key.get(q, {}))

            if not student_ans:
                results.append({
                    "question": q,
                    "student_answer": "",
                    "correct_answer": correct_ans,
                    "marks_awarded": 0,
                    "max_marks": 1,
                    "ai_feedback": "Not attempted.",
                    "teacher_override": None
                })
                continue

            prompt = f"""You are a strict university exam evaluator grading a Very Short Answer Question (VSAQ).
The student's answer should be brief but must capture the correct concept — it is NOT expected to be a single word.

Question: {q}
Model Answer: {correct_ans}
Key Concepts Expected: {', '.join(keywords) if keywords else 'See model answer'}

Student Answer: {student_ans}

Grading Rule:
- Award 1 mark if the student's answer correctly captures the core concept, even if phrased differently.
- Award 0 marks if the answer is wrong, irrelevant, or too vague to be considered correct.

Respond ONLY in this exact JSON format:
{{
  "marks": <0 or 1>,
  "feedback": "<one sentence: why correct or why incorrect>"
}}"""

            try:
                raw = self.rotator.generate_with_retry(prompt)
                raw = raw.strip("```json").strip("```").strip()
                data = json.loads(raw)
                results.append({
                    "question": q,
                    "student_answer": student_ans,
                    "correct_answer": correct_ans,
                    "marks_awarded": min(1, max(0, int(data.get("marks", 0)))),
                    "max_marks": 1,
                    "ai_feedback": data.get("feedback", ""),
                    "teacher_override": None
                })
            except Exception as e:
                results.append({
                    "question": q,
                    "student_answer": student_ans,
                    "correct_answer": correct_ans,
                    "marks_awarded": 0,
                    "max_marks": 1,
                    "ai_feedback": f"[Grading error: {e}]",
                    "teacher_override": None
                })

        return results

    # ─────────────────────────────────────────────────────────────
    # Part B grading — 5 units, 10 marks each
    # ─────────────────────────────────────────────────────────────
    def grade_part_b(self, student_answers: dict, answer_key: dict) -> list:
        results = []
        part_b_key = answer_key.get("part_b", {})

        units = {
            "Unit 1": ["Q1", "Q2"],
            "Unit 2": ["Q3", "Q4"],
            "Unit 3": ["Q5", "Q6"],
            "Unit 4": ["Q7", "Q8"],
            "Unit 5": ["Q9", "Q10"],
        }

        for unit_name, q_options in units.items():
            attempted_q = None
            for q in q_options:
                if student_answers.get(q, "").strip():
                    attempted_q = q
                    break

            if not attempted_q:
                results.append({
                    "unit": unit_name,
                    "question": "Not attempted",
                    "student_answer": "",
                    "correct_answer": "",
                    "marks_awarded": 0,
                    "max_marks": 10,
                    "ai_feedback": "No question attempted for this unit.",
                    "concepts_covered": [],
                    "concepts_missing": [],
                    "teacher_override": None
                })
                continue

            student_ans = student_answers[attempted_q]
            correct_ans, keywords = self._parse_key_entry(part_b_key.get(attempted_q, {}))

            original_num = int(re.search(r'\d+', attempted_q).group()) + 10
            display_q = f"Q{original_num}"

            prompt = f"""You are a strict but fair university exam evaluator. Grade this long answer out of 10 marks.

Unit: {unit_name}
Question: {display_q}

Model Answer:
{correct_ans}

Key Concepts Expected: {', '.join(keywords)}

Student Answer:
{student_ans}

Grading Rubric:
- 9-10: Complete, accurate, well-explained with all key concepts
- 7-8: Mostly correct, minor gaps in explanation
- 5-6: Partially correct, covers some key points
- 3-4: Shows basic understanding but significant gaps
- 1-2: Very limited understanding, mostly incorrect
- 0: Not attempted or completely wrong

Respond ONLY in this exact JSON format:
{{
  "marks": <integer 0-10>,
  "feedback": "<2-3 sentences: what was good, what was missing>",
  "concepts_covered": ["list", "of", "concepts", "student", "got", "right"],
  "concepts_missing": ["list", "of", "missing", "or", "wrong", "concepts"]
}}"""

            try:
                raw = self.rotator.generate_with_retry(prompt)
                raw = raw.strip("```json").strip("```").strip()
                data = json.loads(raw)
                results.append({
                    "unit": unit_name,
                    "question": display_q,
                    "student_answer": student_ans,
                    "correct_answer": correct_ans,
                    "marks_awarded": min(10, max(0, int(data.get("marks", 0)))),
                    "max_marks": 10,
                    "ai_feedback": data.get("feedback", ""),
                    "concepts_covered": data.get("concepts_covered", []),
                    "concepts_missing": data.get("concepts_missing", []),
                    "teacher_override": None
                })
            except Exception as e:
                results.append({
                    "unit": unit_name,
                    "question": display_q,
                    "student_answer": student_ans,
                    "correct_answer": correct_ans,
                    "marks_awarded": 0,
                    "max_marks": 10,
                    "ai_feedback": f"[Grading error: {e}]",
                    "concepts_covered": [],
                    "concepts_missing": [],
                    "teacher_override": None
                })

        return results

    # ─────────────────────────────────────────────────────────────
    # Totals
    # ─────────────────────────────────────────────────────────────
    def calculate_totals(self, part_a_results: list, part_b_results: list) -> dict:
        part_a_total = sum(r["marks_awarded"] for r in part_a_results)
        part_b_total = sum(r["marks_awarded"] for r in part_b_results)
        grand_total = part_a_total + part_b_total
        grand_max = 60
        return {
            "part_a_total": part_a_total,
            "part_a_max": 10,
            "part_b_total": part_b_total,
            "part_b_max": 50,
            "grand_total": grand_total,
            "grand_max": grand_max,
            "percentage": round((grand_total / grand_max) * 100, 1),
            "grade": self._get_grade(grand_total, grand_max)
        }

    def _get_grade(self, marks: int, max_marks: int) -> str:
        p = (marks / max_marks) * 100
        if p >= 90: return "O (Outstanding)"
        if p >= 75: return "A+ (Excellent)"
        if p >= 60: return "A (Good)"
        if p >= 50: return "B (Above Average)"
        if p >= 40: return "C (Pass)"
        return "F (Fail)"

    def evaluate(self, ocr_result: dict, answer_key_path: str, session_id: str, output_dir: str) -> dict:
        print("🔄 Loading answer key...")
        answer_key = self.load_answer_key(answer_key_path)

        print("🔄 Splitting questions from OCR text...")
        split = self.split_questions(ocr_result["full_text"])
        part_a_answers = split["part_a"]
        part_b_answers = split["part_b"]
        print(f"   Part A answers found: {len(part_a_answers)}")
        print(f"   Part B answers found: {len(part_b_answers)}")

        print("🔄 Grading Part A (10 VSAQs × 1 mark)...")
        part_a = self.grade_part_a(part_a_answers, answer_key)

        print("🔄 Grading Part B (5 units × 10 marks)...")
        part_b = self.grade_part_b(part_b_answers, answer_key)

        totals = self.calculate_totals(part_a, part_b)

        evaluation = {
            "session_id": session_id,
            "subject": answer_key.get("subject", "Unknown"),
            "student_name": answer_key.get("student_name", ""),
            "part_a": part_a,
            "part_b": part_b,
            "totals": totals
        }

        out_path = os.path.join(output_dir, session_id, "evaluation.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(evaluation, f, indent=4, ensure_ascii=False)

        print(f"✅ Evaluation complete! Total: {totals['grand_total']}/60")
        return evaluation
