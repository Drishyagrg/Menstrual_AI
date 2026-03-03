"""
Chatbot Service — Upgraded with TF-IDF + Cosine Similarity NLP.
Old keyword matching is replaced by semantic intent detection.
"""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from apps.chatbot.knowledge import FAQ_KNOWLEDGE, INTENT_CORPUS
from apps.cycles.models import CycleRecord, ChatMessage
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
    variability_type,
    mean_cycle_length,
    confidence_interval,
)
from apps.predictions.services import infer_daily_suggestions


# ============= TF-IDF Intent Matching Engine =============

def _build_intent_index():
    """
    Build TF-IDF vectorizer from the intent corpus at module load.
    Returns: vectorizer, tfidf_matrix, intent_labels (one per row).
    """
    all_phrases = []
    intent_labels = []
    for intent_key, phrases in INTENT_CORPUS.items():
        for phrase in phrases:
            all_phrases.append(phrase.lower())
            intent_labels.append(intent_key)

    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(all_phrases)
    return vectorizer, tfidf_matrix, intent_labels


# Pre-build index on module import (fast — small corpus)
_VECTORIZER, _TFIDF_MATRIX, _INTENT_LABELS = _build_intent_index()

SIMILARITY_THRESHOLD = 0.25  # Minimum cosine similarity to consider a match


def detect_intent(message):
    """
    Detect user intent using TF-IDF + Cosine Similarity.
    Returns: (intent_key, confidence_score) or (None, 0.0)
    Example: "when is my period" → ("next_period", 0.87)
    """
    msg_vector = _VECTORIZER.transform([message.lower().strip()])
    similarities = cosine_similarity(msg_vector, _TFIDF_MATRIX).flatten()
    best_idx = int(np.argmax(similarities))
    best_score = float(similarities[best_idx])

    if best_score >= SIMILARITY_THRESHOLD:
        return _INTENT_LABELS[best_idx], round(best_score, 3)
    return None, 0.0


# ============= Confidence Info Helper =============

def _get_confidence_info(cycles):
    """Helper to compute CI for chatbot response."""
    from apps.ml_engine.regression import prepare_cycle_data
    if len(cycles) < 3:
        return None, None
    lengths = prepare_cycle_data(cycles)
    std_dev = float(np.std(lengths))
    mean = mean_cycle_length(cycles)
    if mean is None:
        return None, None
    lower, upper = confidence_interval(mean, std_dev)
    return lower, upper


# ============= Main Chatbot Response =============

def chatbot_response(message, user):
    """
    NLP-powered Chatbot — Section 4.10 (Upgraded).
    Uses TF-IDF + Cosine Similarity for intent detection.
    Falls back to FAQ keyword matching if no intent is detected.

    Handles:
    1. Next period prediction queries
    2. Cycle regularity queries
    3. Confidence interval / uncertainty
    4. Mean cycle length queries
    5. Mood / feel queries → daily suggestions
    6. Variability queries
    7. Emotional state classification
    8. General FAQ knowledge base
    9. Default fallback
    """
    msg = message.lower().strip()
    cycles = list(CycleRecord.objects.filter(user=user.userprofile).order_by("start_date"))

    # Step 1: Detect intent via TF-IDF + Cosine Similarity
    intent, confidence = detect_intent(message)

    # 1. Next period prediction
    if intent == "next_period":
        predicted = predict_next_start_date(cycles)
        if predicted:
            ci_lower, ci_upper = _get_confidence_info(cycles)
            reply = f"Your next period is expected around {predicted}."
            if ci_lower and ci_upper:
                reply += f" The confidence range is {ci_lower}–{ci_upper} days cycle length."
            return reply
        return "I need at least 2 cycle records to predict your next period. Please log more cycles."

    # 2. Cycle regularity
    if intent == "regularity":
        var = cycle_variability(cycles)
        v_type = variability_type(var)
        if var is None:
            return "I need at least 3 cycle records to analyze your cycle regularity."
        return (
            f"Your cycle variability (standard deviation) is {var} days. "
            f"This is classified as: {v_type}. "
            f"A variability below 2 days is regular; above 5 days is irregular."
        )

    # 3. Confidence / accuracy
    if intent == "confidence":
        ci_lower, ci_upper = _get_confidence_info(cycles)
        if ci_lower and ci_upper:
            return (
                f"The predicted cycle length has a 95% confidence interval of "
                f"{ci_lower} to {ci_upper} days. "
                "This means the actual cycle length is expected to fall within this range."
            )
        return "I need more cycle data to compute a confidence interval."

    # 4. Mean cycle length
    if intent == "average_cycle":
        mean = mean_cycle_length(cycles)
        if mean:
            return f"Your average cycle length is {mean} days, based on {len(cycles)} logged cycles."
        return "I need at least 2 cycle records to calculate your average cycle length."

    # 5. Mood / feel / suggestions
    if intent == "mood_suggestions":
        suggestions = infer_daily_suggestions(user, cycles)
        return " ".join(suggestions) if suggestions else "You seem fine today. Keep tracking!"

    # 6. Variability
    if intent == "variability":
        var = cycle_variability(cycles)
        if var is not None:
            return (
                f"Your cycle variability is {var} days (standard deviation). "
                f"Classification: {variability_type(var)}."
            )
        return "Log at least 3 cycles to compute variability."

    # 7. Emotional state classification
    if intent == "emotional_state":
        from apps.ml_engine.emotional_state import EmotionalStateClassifier
        from apps.cycles.models import DailyLog
        latest_log = DailyLog.objects.filter(user=user.userprofile).order_by("-log_date").first()
        if latest_log:
            # Compute cycle day
            cycle_day = 14
            if cycles:
                cycle_day = max(1, min((latest_log.log_date - cycles[-1].start_date).days, 35))
            mood = latest_log.mood or "neutral"
            result = EmotionalStateClassifier.classify(cycle_day, [mood])
            return (
                f"Based on your latest log, your emotional state is: **{result['state']}** "
                f"({result['subtype']}). {result['suggestion']}"
            )
        return "I need at least one daily log to classify your emotional state. Please log today's check-in."

    # 8. General FAQ knowledge base (keyword fallback)
    for key in FAQ_KNOWLEDGE:
        if key in msg:
            return FAQ_KNOWLEDGE[key]

    # 9. Default fallback
    return (
        "I can help with menstrual health queries. Try asking: "
        "'When is my next period?', 'Is my cycle regular?', "
        "'What does my variability mean?', 'How do I feel today?', "
        "or 'What is my emotional state?'"
    )


def save_chat_message(user_profile, user_message, system_response):
    """Persist chat history to DB — matches ChatMessage in ER diagram."""
    ChatMessage.objects.create(
        user=user_profile,
        user_message=user_message,
        system_response=system_response,
    )