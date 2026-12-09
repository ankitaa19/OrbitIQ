"""Keep routine tests offline even when a developer has local provider credentials."""
import os
os.environ["ORBITIQ_LLM_PROVIDER"]="none"
os.environ["GEMINI_API_KEY"]=""
os.environ["OPENAI_API_KEY"]=""
os.environ["GROQ_API_KEY"]=""
os.environ["HF_HUB_OFFLINE"]="1"
os.environ["TRANSFORMERS_OFFLINE"]="1"
