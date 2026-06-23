"""Embeddings service for Forage."""

import math

import faiss
import numpy as np
from flask import current_app
from flask_sqlalchemy.session import Session
from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError

from app.dbutils.conversations import get_speaker_turns_by_project
from app.dbutils.projects import update_project
from app.models import Project, db
from app.models.speaker_turn import SpeakerTurn
from app.utils.forage import chunks, get_encoder

BATCH_SIZE = 128


def build_faiss_index(corpus_project: Project, session: Session | None = None) -> None:
    """
    Build a FAISS index for a corpus. Calculates embeddings in batches
    and builds the index in a single transaction.

    Args:
        corpus_project: The corpus Project object to build the index for
        session: The session to use for the database operations
    """
    # Get speaker turns
    speaker_turns = list(get_speaker_turns_by_project(corpus_project))
    num_turns = len(speaker_turns)
    if not speaker_turns or num_turns == 0:
        current_app.logger.warning(
            f"No speaker turns found for project '{corpus_project.name}'. Skipping."
        )
        return

    num_batches = math.ceil(num_turns / BATCH_SIZE)
    current_app.logger.info(
        f"Starting embeddings for '{corpus_project.name}':"
        f" {num_turns} speaker turns, {num_batches} batch(es)"
    )

    # Calculate embeddings
    encode = get_encoder()
    corpus_embeddings: list[list[float]] = []
    index_mappings = []
    for batch_num, batch in enumerate(chunks(speaker_turns, BATCH_SIZE), start=1):
        current_app.logger.info(
            f"Embedding batch {batch_num}/{num_batches} for '{corpus_project.name}'"
        )
        embeddings = encode([" ".join(turn.words) for turn in batch])
        offset = len(corpus_embeddings)
        for i, (turn, emb) in enumerate(
            zip(batch, embeddings, strict=True), start=offset
        ):
            corpus_embeddings.append(np.round(emb, 5).tolist())
            index_mappings.append({"id": turn.id, "index_in_corpus": i})

    db.session.execute(update(SpeakerTurn), index_mappings)

    current_app.logger.info(
        f"Embeddings complete for '{corpus_project.name}'."
        f" Building FAISS index ({num_turns} vectors)..."
    )

    # Build index
    vector_length = len(corpus_embeddings[0])
    rows = np.zeros((num_turns, vector_length), dtype="float32")

    for i, embedding in enumerate(corpus_embeddings):
        vector = np.array(embedding, dtype="float32")
        if vector.shape[0] != vector_length:
            raise ValueError(
                f"Inconsistent length: expected {vector_length}, got {vector.shape[0]}"
            )
        rows[i] = vector

    quantizer = faiss.IndexFlatIP(vector_length)
    nlist = max(1, int(math.sqrt(num_turns)))  # ensure at least 1 list
    faiss_index = faiss.IndexIVFPQ(
        quantizer,
        vector_length,
        nlist,
        vector_length // 2,  # number of subquantizers
        4,  # bits per code (4 = 16 centroids per subquantizer)
    )

    current_app.logger.info(
        f"Training FAISS index for '{corpus_project.name}' (nlist={nlist})..."
    )
    faiss_index.train(rows)
    faiss_index.add(rows)

    current_app.logger.info(
        f"Serializing and saving FAISS index for '{corpus_project.name}'..."
    )
    serialized_index = faiss.serialize_index(faiss_index)
    try:
        update_project(
            commit=True, faiss_index=serialized_index, project=corpus_project
        )
    except SQLAlchemyError as e:
        if session:
            session.rollback()
        current_app.logger.error(f"Database error during indexing: {e}")
        raise
    except Exception as e:
        if session:
            session.rollback()
        current_app.logger.error(f"Unexpected error during indexing: {e}")
        raise
