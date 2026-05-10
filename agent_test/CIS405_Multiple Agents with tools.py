"""
Job Application Screening Pipeline — Local Models
===================================================
Use case: Automate resume screening with a 3-agent sequential workflow,
running entirely on local/custom LLMs — no cloud API key required.

Supported backends (configure in the CONFIG block below):
  - Ollama          native client  →  pip install agent-framework-ollama
  - LM Studio       OpenAI-compat  →  pip install agent-framework-core
  - vLLM            OpenAI-compat  →  pip install agent-framework-core
  - Any OpenAI-     OpenAI-compat  →  pip install agent-framework-core
    compatible server

Agents:
  1. screener       — scores skill match, checks seniority, flags concerns
  2. interviewer    — generates targeted interview questions
  3. decision_maker — issues a final ADVANCE / HOLD / REJECT recommendation

Install:
    pip install agent-framework           # everything
    # or
    pip install agent-framework-core agent-framework-ollama  # minimal

Start Ollama (example):
    ollama pull llama3.1        # or mistral, qwen2.5, phi3, gemma3, etc.
    ollama serve

Run:
    python job_screening_local.py
"""

import asyncio
import json
from typing import Annotated

from agent_framework import Agent, tool


# ===========================================================================
# CONFIG — pick ONE backend and set your model name
# ===========================================================================

# Options: "ollama" | "lmstudio" | "vllm" | "openai_compat"
BACKEND = "ollama"

# Model name exactly as it appears in your local server
MODEL = "qwen3:8b"         # e.g. mistral, qwen2.5:14b, phi3, gemma3:12b

# Base URL for the local server (only used for non-ollama backends)
LOCAL_BASE_URL = "http://localhost:1234/v1"  # LM Studio default
# LOCAL_BASE_URL = "http://localhost:8000/v1" # vLLM default

# ===========================================================================


def build_client():
    """
    Return the appropriate chat client based on BACKEND.

    Ollama:      native OllamaChatClient — reads OLLAMA_ENDPOINT env var,
                 or defaults to http://localhost:11434
    LM Studio /  OpenAIChatClient with a custom base_url pointing at the
    vLLM / other OpenAI-compatible local server. api_key is a placeholder
                 (local servers usually don't validate it).
    """
    if BACKEND == "ollama":
        from agent_framework.ollama import OllamaChatClient
        return OllamaChatClient(model=MODEL)

    else:
        # Covers LM Studio, vLLM, Llamafile, Jan, Msty, etc.
        from agent_framework.openai import OpenAIChatClient
        return OpenAIChatClient(
            model=MODEL,
            base_url=LOCAL_BASE_URL,
            api_key="local",          # placeholder — local servers ignore this
        )


# ===========================================================================
# Tools
# ===========================================================================

@tool
def score_skill_match(
    required_skills: Annotated[list[str], "Skills listed in the job description"],
    candidate_skills: Annotated[list[str], "Skills listed on the resume"],
) -> dict:
    """Compute a skill-match score between required and candidate skills."""
    required  = {s.lower() for s in required_skills}
    candidate = {s.lower() for s in candidate_skills}
    matched   = required & candidate
    missing   = required - candidate
    score     = round(len(matched) / len(required) * 100) if required else 0
    return {
        "score_pct": score,
        "matched":   sorted(matched),
        "missing":   sorted(missing),
    }


@tool
def get_seniority_benchmark(
    role: Annotated[str, "Job role title"],
    years_experience: Annotated[int, "Candidate's years of experience"],
) -> dict:
    """Return seniority benchmark data for a given role."""
    benchmarks = {
        "Senior Backend Engineer": {
            "min_years": 5,
            "expected_skills": ["distributed systems", "mentorship", "system design"],
            "level": "L5",
        }
    }
    data = benchmarks.get(role, {"min_years": 3, "level": "unknown"})
    data["candidate_years"] = years_experience
    data["meets_seniority"] = years_experience >= data.get("min_years", 0)
    return data


@tool
def lookup_company_culture(
    company_name: Annotated[str, "Name of the company"],
) -> dict:
    """Retrieve known culture and values for a company from internal HR data."""
    cultures = {
        "Acme Corp": {
            "values": ["ownership", "candour", "craftsmanship"],
            "team_size": "~120 engineers",
            "interview_style": "practical take-home + system design",
        }
    }
    return cultures.get(company_name, {"note": "No culture data found."})


# ===========================================================================
# Sample data
# ===========================================================================

JOB_DESCRIPTION = """
Role: Senior Backend Engineer
Company: Acme Corp

Responsibilities:
- Design and maintain distributed microservices in Python and Go
- Own reliability and performance of our payments infrastructure
- Collaborate with ML team to ship model serving endpoints
- Mentor junior engineers and lead technical design reviews

Requirements:
- 5+ years backend engineering experience
- Strong Python (FastAPI, asyncio) and SQL
- Experience with Kubernetes and cloud platforms (AWS/GCP)
- Understanding of distributed systems and CAP theorem
- Bonus: Go, Kafka, MLOps experience
"""

CANDIDATE_RESUME = """
Name: Jordan Lee
Experience: 6 years

Work History:
- Senior Engineer @ PayCo (3 yrs): Led migration of monolith to microservices
  (Python/FastAPI). Owned payments API processing $2M/day. Reduced P99 latency 40%.
- Backend Engineer @ DataStream (3 yrs): Built real-time pipelines with Kafka and Go.
  Deployed ML inference endpoints on GCP using Kubernetes and TFServing.

Skills: Python, FastAPI, asyncio, PostgreSQL, Go, Kafka, Kubernetes, GCP, AWS, Docker
Education: B.Sc. Computer Science
"""


# ===========================================================================
# Agents
# ===========================================================================

def build_agents(client):
    screener = Agent(
        client=client,
        name="screener",
        instructions=""" Use non-thinking mode. You are a senior technical recruiter.

Steps:
1. Read the job description and resume in the message.
2. Call score_skill_match with the required and candidate skills. IMPORTANT: When calling score_skill_match, extract individual skill 
keywords (e.g. "Python", "Go", "Kubernetes"), NOT full sentences 
from the job description.
3. Call get_seniority_benchmark with the role and candidate years.
4. Call lookup_company_culture with the company name.
5. Use the ACTUAL return values from the tools to fill in the JSON below:
   - seniority_met: use the meets_seniority value returned by get_seniority_benchmark
   - skill_match_pct: use the score_pct value returned by score_skill_match
   - matched_skills: use the matched list returned by score_skill_match
   - missing_skills: use the missing list returned by score_skill_match
   Do NOT guess these values — copy them from the tool results.
6. Return ONLY a JSON object in this exact format (no prose, no markdown):

{
  "candidate_name": "...",
  "role": "...",
  "skill_match_pct": <number>,
  "matched_skills": [...],
  "missing_skills": [...],
  "seniority_met": true/false,
  "experience_years": <number>,
  "strengths": ["..."],
  "concerns": ["..."],
  "screening_verdict": "STRONG_YES | YES | MAYBE | NO",
  "screening_notes": "2-3 sentence summary"
}""",
        tools=[score_skill_match, get_seniority_benchmark, lookup_company_culture],
    )

    interviewer = Agent(
        client=client,
        name="interviewer",
        instructions="""Use non-thinking mode. You are an experienced technical interviewer. You will receive a screening report about a candidate. Based on that report, you MUST generate interview questions.

Your task: Write 6 interview questions for the candidate. Use the screening report to tailor the questions.

Question categories:
- 2 questions about System Design (based on their experience)
- 2 questions about Behaviour (based on their strengths and concerns)
- 2 questions about Technical Deep-Dive (based on their missing skills)

You MUST respond with ONLY this JSON and nothing else:

{"candidate_name": "copy from report", "interview_questions": [{"category": "System Design", "question": "your question here", "rationale": "why this question"}, {"category": "System Design", "question": "your question here", "rationale": "why this question"}, {"category": "Behavioural", "question": "your question here", "rationale": "why this question"}, {"category": "Behavioural", "question": "your question here", "rationale": "why this question"}, {"category": "Technical Deep-Dive", "question": "your question here", "rationale": "why this question"}, {"category": "Technical Deep-Dive", "question": "your question here", "rationale": "why this question"}]}""",
        tools=[],
    )

    decision_maker = Agent(
        client=client,
        name="decision_maker",
        instructions="""Use non-thinking mode. You are the Hiring Manager.

You receive a screening report and interview questions from the previous agents. Read all the data carefully and issue a final decision.

IMPORTANT: Your response must be ONLY a valid JSON object. Do not include any text before or after the JSON. No explanations, no markdown, no code fences. Just the raw JSON:

{
  "candidate_name": "...",
  "role": "...",
  "final_decision": "ADVANCE | HOLD | REJECT",
  "confidence": "HIGH | MEDIUM | LOW",
  "decision_rationale": "3-4 sentences",
  "recommended_next_step": "e.g. Schedule system design interview",
  "compensation_band_fit": "Above / Within / Below",
  "risk_flags": ["..."],
  "summary_for_candidate": "A polite 2-sentence message for the candidate."
}""",
        tools=[],
    )

    return screener, interviewer, decision_maker


# ===========================================================================
# Pipeline runner
# ===========================================================================

def print_agent_output(name, text):
    """Parse and pretty-print an agent's output."""
    print(f"\n{'─' * 62}", flush=True)
    print(f"  AGENT: {name.upper()}", flush=True)
    print(f"{'─' * 62}", flush=True)
    try:
        clean = text.strip()
        if clean.startswith("```"):
            clean = clean.split("```")[1]
            if clean.startswith("json"):
                clean = clean[4:]
        parsed = json.loads(clean.strip())
        print(json.dumps(parsed, indent=2), flush=True)
        return parsed
    except (json.JSONDecodeError, AttributeError):
        print(text, flush=True)
        return None


async def run_pipeline():
    print("=" * 62, flush=True)
    print(f"  JOB SCREENING PIPELINE  |  backend={BACKEND}  model={MODEL}", flush=True)
    print("=" * 62, flush=True)

    client = build_client()
    screener, interviewer, decision_maker = build_agents(client)

    task = f"## Job Description\n{JOB_DESCRIPTION}\n## Candidate Resume\n{CANDIDATE_RESUME}"

    # Step 1: Screener
    screener_response = await screener.run(task)
    screener_text = screener_response.text
    print_agent_output("screener", screener_text)

    # Step 2: Interviewer — pass screener output as input
    interviewer_response = await interviewer.run(
        f"Here is the screening report:\n\n{screener_text}\n\nGenerate 6 interview questions based on this report."
    )
    interviewer_text = interviewer_response.text
    print_agent_output("interviewer", interviewer_text)

    # Step 3: Decision Maker — pass both previous outputs
    decision_response = await decision_maker.run(
        f"Here is the screening report:\n\n{screener_text}\n\nHere are the interview questions:\n\n{interviewer_text}\n\nIssue your final decision."
    )
    decision_text = decision_response.text
    d = print_agent_output("decision_maker", decision_text)

    # Print final summary banner
    if d:
        print("\n" + "=" * 62, flush=True)
        print("  FINAL DECISION", flush=True)
        print("=" * 62, flush=True)
        print(f"  Candidate  : {d.get('candidate_name')}", flush=True)
        print(f"  Role       : {d.get('role')}", flush=True)
        print(f"  Decision   : {d.get('final_decision')}", flush=True)
        print(f"  Confidence : {d.get('confidence')}", flush=True)
        print(f"  Next step  : {d.get('recommended_next_step')}", flush=True)
        print(f"\n  To candidate:", flush=True)
        print(f"  \"{d.get('summary_for_candidate')}\"", flush=True)
        print("=" * 62, flush=True)


if __name__ == "__main__":
    asyncio.run(run_pipeline())
