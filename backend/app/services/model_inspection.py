"""Runtime-derived facts about the loaded embedding model and its FAISS index."""
from __future__ import annotations

import hashlib
from typing import Any


def _weight_fingerprint(model: Any) -> str | None:
    digest = hashlib.sha256()
    try:
        parameters = sorted(model.named_parameters(), key=lambda item: item[0])
        for name, parameter in parameters:
            digest.update(name.encode("utf-8"))
            digest.update(str(tuple(parameter.shape)).encode("ascii"))
            digest.update(parameter.detach().cpu().contiguous().numpy().tobytes())
        return digest.hexdigest() if parameters else None
    except Exception:
        return None


def inspect_embedding_model(engine) -> dict[str, Any]:
    model = engine.model
    if model is None:
        return {
            "available": False,
            "status": "unavailable",
            "model_name": engine.model_name,
            "revision": engine.model_revision,
            "error": engine.embedding_error or "Embedding model did not load.",
        }

    transformer = next((module for module in model.modules() if hasattr(module, "auto_model") and hasattr(module, "tokenizer")), None)
    pooling = next((module for module in model.modules() if type(module).__name__ == "Pooling"), None)
    pooling_mode = getattr(pooling, "pooling_mode", None) if pooling else None
    encoder = getattr(transformer, "auto_model", None)
    config = getattr(encoder, "config", None)
    tokenizer = getattr(transformer, "tokenizer", None)
    parameters = list(model.named_parameters())
    total_parameters = sum(parameter.numel() for _, parameter in parameters)
    trainable_parameters = sum(parameter.numel() for _, parameter in parameters if parameter.requires_grad)
    parameter_bytes = sum(parameter.numel() * parameter.element_size() for _, parameter in parameters)

    sample = None
    if tokenizer is not None:
        try:
            sample = tokenizer("OrbitIQ architecture inspection", return_tensors="np", truncation=True)
        except Exception:
            sample = None
    input_shapes = {name: list(value.shape) for name, value in (sample or {}).items()}
    device = str(next(model.parameters()).device) if total_parameters else "unknown"
    get_dimension = getattr(model, "get_embedding_dimension", model.get_sentence_embedding_dimension)
    embedding_dimension = get_dimension()
    modules = [type(module).__name__ for module in model._modules.values()]

    return {
        "available": True,
        "status": "pretrained_inference",
        "model_name": engine.model_name,
        "revision": engine.model_revision,
        "architecture": getattr(config, "architectures", [type(encoder).__name__ if encoder else "unknown"])[0],
        "model_type": getattr(config, "model_type", None),
        "tokenizer": type(tokenizer).__name__ if tokenizer else None,
        "tokenizer_vocab_size": getattr(tokenizer, "vocab_size", None),
        "tokenizer_max_length": getattr(tokenizer, "model_max_length", None),
        "sentence_transformer_max_sequence_length": getattr(model, "max_seq_length", None),
        "sample_tokenized_input_shapes": input_shapes,
        "model_input_names": list(getattr(tokenizer, "model_input_names", [])) if tokenizer else [],
        "encoder_layers": getattr(config, "num_hidden_layers", None),
        "hidden_dimension": getattr(config, "hidden_size", None),
        "attention_heads": getattr(config, "num_attention_heads", None),
        "feed_forward_dimension": getattr(config, "intermediate_size", None),
        "activation": getattr(config, "hidden_act", None),
        "position_embedding_type": getattr(config, "position_embedding_type", None),
        "max_position_embeddings": getattr(config, "max_position_embeddings", None),
        "residual_and_layer_norm": "BERT encoder residual blocks and layer normalization" if config and getattr(config, "model_type", None) == "bert" else None,
        "pooling": {
            "module": type(pooling).__name__ if pooling else None,
            "mode": pooling_mode,
            "mean_tokens": getattr(pooling, "pooling_mode_mean_tokens", pooling_mode == "mean") if pooling else None,
            "cls_token": getattr(pooling, "pooling_mode_cls_token", pooling_mode == "cls") if pooling else None,
            "max_tokens": getattr(pooling, "pooling_mode_max_tokens", pooling_mode == "max") if pooling else None,
        },
        "sentence_embedding_dimension": embedding_dimension,
        "normalization_module_present": "Normalize" in modules,
        "similarity": "FAISS IndexFlatIP over L2-normalized vectors (cosine-equivalent ranking)",
        "total_parameters": total_parameters,
        "trainable_parameters": trainable_parameters,
        "parameter_storage_bytes": parameter_bytes,
        "weight_sha256": _weight_fingerprint(model),
        "inference_device": device,
        "fine_tuned_checkpoint_loaded": bool(getattr(engine, "fine_tuned_checkpoint", False)),
        "model_modules": modules,
        "faiss_available": engine.index is not None,
        "faiss_vectors": int(engine.index.ntotal) if engine.index is not None else 0,
        "faiss_dimension": int(engine.index.d) if engine.index is not None else None,
        "index_error": engine.index_error,
    }
