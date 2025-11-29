# interview/utils_chains.py
import os
import re
import json
from typing import List, Dict, Any

# Django settings import if needed
from django.conf import settings

# Document parsing
import pdfplumber
import docx

# Embeddings and vector store
from sentence_transformers import SentenceTransformer
import numpy as np

# LangChain pieces
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import HuggingFaceEmbeddings
from langchain.vectorstores import Chroma
from langchain.llms import OpenAI  # placeholder - replace with your LLM wrapper
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain

# ---------------------------
# Config (change as needed)
# ---------------------------
EMBEDDING_MODEL_NAME = os.environ.get("SENTENCE_TRANSFORMER", "all-MiniLM-L6-v2")
# Option for LLM: you can use huggingface or any LangChain-compatible LLM
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "hf-instruct")  # e.g., "openai", "huggingface"
# If using HuggingFace or local LLM, configure appropriately
HUGGINGFACE_API_KEY = os.environ.get("HUGGINGFACE_API_KEY", "")

# ---------------------------
# Resume parsing utilities
# ---------------------------
def extract_text_from_pdf(path: str) -> str:
    text_chunks = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text_chunks.append(page.extract_text() or "")
    return "\n".join(text_chunks)

def extract_text_from_docx(path: str) -> str:
    doc = docx.Document(path)
    paragraphs = [p.text for p in doc.paragraphs]
    return "\n".join(paragraphs)

def parse_resume_basic(path: str) -> Dict[str, Any]:
    """
    Very simple resume parser. Returns a dict with fields:
    {name, emails, phones, skills, projects, experience, raw_text}
    For production use, improve with spaCy NER/custom rules or pyresparser.
    """
    if path.lower().endswith(".pdf"):
        raw = extract_text_from_pdf(path)
    else:
        raw = extract_text_from_docx(path)

    # basic email/phone regex extraction
    emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw)
    phones = re.findall(r"\+?\d[\d\-\s]{6,}\d", raw)
    # naive skill extraction: look for a "Skills" section
    skills = []
    m = re.search(r"(?:Skills|Technical Skills|SKILLS)\s*[:\-]?\s*(.+?)(?:\n\n|\n[A-Z][a-z])", raw, re.S | re.I)
    if m:
        skills_block = m.group(1)
        # split on comma or newline
        skills = [s.strip() for s in re.split(r"[,\n;]", skills_block) if s.strip()]

    # fallback: pick common keywords heuristically
    if not skills:
        common = ["python", "django", "flask", "ml", "machine learning", "data", "sql", "tensorflow", "pytorch"]
        found = [k for k in common if re.search(r"\b" + re.escape(k) + r"\b", raw, re.I)]
        skills = found

    # projects: very naive extraction
    projects = re.findall(r"(?:Project|Projects)\s*[:\-]?\s*(.+?)(?:\n\n|\n[A-Z][a-z])", raw, re.S | re.I)
    projects = [p.strip() for p in projects] if projects else []

    name = None
    # Try first line as name if short
    first_line = raw.strip().splitlines()[0] if raw.strip().splitlines() else ""
    if len(first_line.split()) <= 4:
        name = first_line.strip()

    return {
        "name": name or "",
        "emails": list(dict.fromkeys(emails)),
        "phones": list(dict.fromkeys(phones)),
        "skills": skills,
        "projects": projects,
        "raw_text": raw
    }

# ---------------------------
# Embeddings / vector store
# ---------------------------

# use sentence-transformers for local embeddings & also provide a HuggingFaceEmbeddings wrapper for LangChain
_local_embedding_model = None
def get_local_embedding_model():
    global _local_embedding_model
    if _local_embedding_model is None:
        _local_embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _local_embedding_model

def embed_text_list(texts: List[str]) -> List[List[float]]:
    model = get_local_embedding_model()
    embs = model.encode(texts, convert_to_numpy=True).tolist()
    return embs

# Chroma vector store creation (in-memory or persisted to folder)
def create_chroma_from_texts(texts: List[str], metadatas: List[dict], persist_dir: str = None):
    # LangChain HuggingFaceEmbeddings wrapper uses HF, but here we will compute local embeddings and upsert
    hf_embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
    vectordb = Chroma.from_texts(texts, hf_embeddings, metadatas=metadatas, persist_directory=persist_dir)
    return vectordb

# ---------------------------
# LLM chains: question generation & scoring
# ---------------------------

# Prompt template for question generation (strong JSON-only requirement)
QUESTION_GEN_PROMPT = PromptTemplate(
    input_variables=["resume_summary", "role", "num_questions"],
    template="""
You are an interview coach. Given the resume summary below, generate exactly {num_questions} interview questions.
Output MUST be valid JSON array, NOTHING else.

Resume summary:
{resume_summary}

Requirements:
- Produce 2 HR questions, 2 BEHAV questions, and the rest TECH questions derived from the candidate's skills.
- For each question return keys: q (string), type (HR|TECH|BEHAV), model_answer (short), keywords (array of short strings)

Example:
[
  {{"q":"Tell me about yourself","type":"HR","model_answer":"Short model answer","keywords":["background","education"]}},
  ...
]

Return only JSON.
"""
)

def get_llm_chain(llm):
    """Return a LangChain LLMChain for question generation using given llm."""
    return LLMChain(llm=llm, prompt=QUESTION_GEN_PROMPT)

def generate_questions_with_llm(llm, resume_summary: dict, role: str = "", num_questions: int = 8) -> List[dict]:
    """
    Use an LLM chain to generate structured questions.
    llm: LangChain-compatible LLM object (e.g., from langchain.llms).
    """
    chain = get_llm_chain(llm)
    # pass a compact JSON string as resume_summary
    resume_json_str = json.dumps(resume_summary, ensure_ascii=False, indent=0)
    result = chain.run(resume_summary=resume_json_str, role=role, num_questions=num_questions)
    # result expected to be a JSON array string — try to parse
    try:
        data = json.loads(result)
        if isinstance(data, list):
            return data
    except Exception:
        # attempt to extract JSON array via regex
        m = re.search(r"\[[\s\S]*\]", result)
        if m:
            return json.loads(m.group(0))
    raise ValueError("LLM did not return valid JSON for questions. Raw output:\n" + result[:1000])

# ---------------------------
# Scoring function (embeddings + keyword matching)
# ---------------------------
from sklearn.metrics.pairwise import cosine_similarity

def score_answer_embedding(user_answer: str, model_answer: str, keywords: List[str] = None) -> Dict[str, Any]:
    """
    Returns a dictionary: {similarity, keyword_match_ratio, score, matched_keywords}
    Score in 0..5
    """
    try:
        embs = embed_text_list([user_answer, model_answer])
        sim = float(cosine_similarity([embs[0]], [embs[1]])[0][0])
    except Exception:
        sim = 0.0

    matched = []
    kmatch = 0.0
    if keywords:
        user_lower = user_answer.lower()
        for kw in keywords:
            if kw.lower() in user_lower:
                matched.append(kw)
        kmatch = len(matched) / max(1, len(keywords))

    # combine similarity and keyword ratio (weighted)
    combined = 0.7 * sim + 0.3 * kmatch
    # map combined (0..1) to 0..5
    score = round(max(0.0, min(1.0, combined)) * 5, 2)

    return {
        "similarity": sim,
        "keyword_match_ratio": kmatch,
        "matched_keywords": matched,
        "score": score
    }

# ---------------------------
# Example driver for testing locally
# ---------------------------

def example_run_with_file(local_file_path: str = "Project_Report[1].docx"):
    """
    Quick smoke test: parse the provided document, build resume summary,
    call a local LLM wrapper (placeholder) to generate questions,
    compute embeddings for model answers.
    """
    # parse resume
    parsed = parse_resume_basic(local_file_path)
    print("Parsed resume summary keys:", parsed.keys())

    # create a simple LLM - placeholder: replace with a real LLM e.g., HuggingFaceHub or local model
    # Example: using OpenAI via LangChain (if you have key), or an HF wrapper
    llm = None
    # you must set your preferred LangChain LLM here. For testing purpose, we try a no-op LLM placeholder:
    try:
        # if you have an OpenAI key and want to test:
        # from langchain.llms import OpenAI
        # llm = OpenAI(openai_api_key=os.environ.get("OPENAI_API_KEY"))
        raise Exception("No LLM configured - replace this with your LangChain LLM (HuggingFace or OpenAI).")
    except Exception as e:
        print("LLM placeholder: configure a real LLM to run question generation. Error:", e)
        return

    # generate questions
    try:
        questions = generate_questions_with_llm(llm, parsed, role="Software Engineer", num_questions=8)
    except Exception as e:
        print("Question generation failed:", e)
        return

    # compute embeddings for model answers
    for idx, q in enumerate(questions, start=1):
        ans = q.get("model_answer", "")
        emb = embed_text_list([ans])[0]
        q["model_embedding"] = emb

    print("Generated questions (sample):", questions[:2])
    return questions
