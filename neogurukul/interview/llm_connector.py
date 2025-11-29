# interview/llm_connector.py
import os
from typing import Any, Optional

# LangChain LLM wrappers
from langchain.llms import HuggingFaceHub
from langchain import HuggingFacePipeline

# Transformers (for local pipeline)
from transformers import pipeline, AutoModelForSeq2SeqLM, AutoTokenizer, TextGenerationPipeline, AutoModelForCausalLM

# NOTE: choose a small instruction model for quick tests (FLAN-T5 family is good for seq2seq)
# If you pick causal models, use the causal wrapper.

HUGGINGFACE_API_KEY = os.environ.get("HUGGINGFACE_API_KEY", "")
# Example default models (you can change repo_id to any instruction-tuned model you prefer)
HF_HUB_MODEL = os.environ.get("HF_HUB_MODEL", "google/flan-t5-base")  # good for JSON generation
LOCAL_MODEL = os.environ.get("LOCAL_MODEL", "google/flan-t5-base")     # same as fallback for local

# ---------- Option A: HuggingFace Hub LLM (via LangChain HuggingFaceHub) ----------
def get_hf_hub_llm(repo_id: Optional[str] = None, token: Optional[str] = None, max_length: int = 512, temperature: float = 0.1) -> HuggingFaceHub:
    """
    Returns a LangChain HuggingFaceHub LLM object.
    Requires HUGGINGFACE_API_KEY in env or pass token.
    repo_id: model repo on HF (default google/flan-t5-base)
    """
    repo = repo_id or HF_HUB_MODEL
    hf_token = token or HUGGINGFACE_API_KEY
    if not hf_token:
        raise ValueError("HUGGINGFACE_API_KEY not set. Set env var or pass token argument.")
    # LangChain wrapper for HuggingFaceHub
    llm = HuggingFaceHub(repo_id=repo, huggingfacehub_api_token=hf_token,
                         model_kwargs={"temperature": temperature, "max_length": max_length})
    return llm


# ---------- Option B: Local transformers pipeline wrapped into LangChain ----------

def get_local_transformers_llm(model_name: Optional[str] = None, device: int = -1, max_new_tokens: int = 256, temperature: float = 0.1):
    """
    Build a local transformers pipeline and wrap with LangChain's HuggingFacePipeline.
    device = -1 (CPU), 0 (GPU) etc.
    For seq2seq/instruction models (flan-t5) use AutoModelForSeq2SeqLM,
    For causal models use AutoModelForCausalLM.

    Returns: LangChain HuggingFacePipeline object (callable .generate or .run as LLM)
    """
    model_name = model_name or LOCAL_MODEL

    # We attempt seq2seq (recommended for instruction -> JSON). If you want causal, adapt below.
    try:
        tokenizer = AutoTokenizer.from_pretrained(model_name)
    except Exception:
        # some models require use_fast=False or trust_remote_code=True — adapt if needed
        tokenizer = AutoTokenizer.from_pretrained(model_name, use_fast=True)

    try:
        # For seq2seq (flan-t5 etc.)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
        # create pipeline
        tx_pipe = pipeline("text2text-generation", model=model, tokenizer=tokenizer,
                           device=device, max_new_tokens=max_new_tokens, do_sample=False, temperature=temperature)
    except Exception:
        # fallback for causal models
        model = AutoModelForCausalLM.from_pretrained(model_name)
        tx_pipe = pipeline("text-generation", model=model, tokenizer=tokenizer,
                           device=device, max_new_tokens=max_new_tokens, do_sample=False, temperature=temperature)

    # Wrap with LangChain's HuggingFacePipeline
    llm = HuggingFacePipeline(pipeline=tx_pipe)
    return llm


# ---------- Helper: choose default LLM ----------
def get_default_llm(prefer_local: bool = False) -> Any:
    """
    Return a LangChain-compatible LLM instance.
    Set prefer_local=True to use local transformers pipeline (if you have models downloaded).
    """
    if prefer_local:
        return get_local_transformers_llm()
    else:
        return get_hf_hub_llm()
