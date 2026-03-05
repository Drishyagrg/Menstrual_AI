"""
Chatbot Service — Fully Upgraded NLP Engine.

Upgrades applied:
1. TF-IDF with n-grams (1,3) + stop words — phrase-aware matching
2. Multi-level confidence scoring (High / Medium / Low tiers)
3. Topic boundary detection — rejects off-topic queries
4. Emergency detection — safety-first rule layer
5. DB-driven FAQ knowledge base (admin-configurable)
6. Confidence score persisted to ChatMessage for analytics
7. Personalized responses — interprets numbers with human meaning
8. Intent chaining — context memory for short follow-ups
"""

import numpy as np
from datetime import date
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from apps.chatbot.knowledge import (
    FAQ_KNOWLEDGE,
    INTENT_CORPUS,
    MEDICAL_TERMS,
    EMERGENCY_TERMS,
)
from apps.cycles.models import CycleRecord, ChatMessage
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
    variability_type,
    mean_cycle_length,
    confidence_interval,
)
from apps.predictions.services import infer_daily_suggestions


# ════════════════════════════════════════════════════════
# 1. TF-IDF Intent Matching Engine — n-gram upgraded
# ════════════════════════════════════════════════════════

def _build_intent_index():
    """
    Build TF-IDF vectorizer from the intent corpus at module load.
    Uses n-grams (1,3) for phrase-level awareness.
    Returns: vectorizer, tfidf_matrix, intent_labels.
    """
    all_phrases = []
    intent_labels = []
    for intent_key, phrases in INTENT_CORPUS.items():
        for phrase in phrases:
            all_phrases.append(phrase.lower())
            intent_labels.append(intent_key)

    # n-grams (1,3) means single words AND 2-3 word phrases are matched
    # e.g. "missed period", "late period", "confidence range" match as phrases
    vectorizer = TfidfVectorizer(ngram_range=(1, 3), stop_words='english')
    tfidf_matrix = vectorizer.fit_transform(all_phrases)
    return vectorizer, tfidf_matrix, intent_labels


# Pre-build on module import (fast — small corpus)
_VECTORIZER, _TFIDF_MATRIX, _INTENT_LABELS = _build_intent_index()

# ─── Confidence Tiers ────────────────────────────────────
HIGH_CONFIDENCE   = 0.60   # Direct answer
MEDIUM_CONFIDENCE = 0.35   # Answer with "I think you're asking about..."
LOW_CONFIDENCE    = 0.35   # Below this → fallback


def detect_intent(message):
    """
    Detect user intent using TF-IDF + Cosine Similarity (n-gram aware).
    Returns: (intent_key, confidence_score) or (None, 0.0)

    Confidence tiers:
      > 0.60 → high confidence  → direct answer
      0.35–0.60 → medium        → hedged answer ("I think you're asking about...")
      < 0.35 → low              → fallback
    """
    msg_vector = _VECTORIZER.transform([message.lower().strip()])
    similarities = cosine_similarity(msg_vector, _TFIDF_MATRIX).flatten()
    best_idx = int(np.argmax(similarities))
    best_score = float(similarities[best_idx])

    if best_score >= LOW_CONFIDENCE:
        return _INTENT_LABELS[best_idx], round(best_score, 3)
    return None, 0.0


# ════════════════════════════════════════════════════════
# 2. Topic Boundary Detection
# ════════════════════════════════════════════════════════

def _is_on_topic(message):
    """
    Check if message relates to menstrual health topics.
    Returns True if at least one medical term is present.
    """
    msg = message.lower()
    return any(term in msg for term in MEDICAL_TERMS)


BOUNDARY_RESPONSE = (
    "I specialise in menstrual health and cycle tracking. "
    "Ask me about your period, predictions, PMS, mood patterns, or cycle regularity."
)


# ════════════════════════════════════════════════════════
# 3. Emergency Detection
# ════════════════════════════════════════════════════════

def _check_emergency(message):
    """
    Rule-based emergency detection — runs BEFORE any NLP.
    Returns emergency response string if triggered, else None.
    """
    msg = message.lower()
    if any(term in msg for term in EMERGENCY_TERMS):
        return (
            "⚠️ Those symptoms may require urgent medical attention. "
            "Please consult a healthcare professional or visit your nearest clinic immediately. "
            "If it's an emergency, call your local emergency services."
        )
    return None


# ════════════════════════════════════════════════════════
# 4. DB-Driven FAQ Loader
# ════════════════════════════════════════════════════════

def _load_faq_knowledge():
    """
    Load FAQ entries from DB (FAQ model) if available.
    Falls back to static FAQ_KNOWLEDGE dict if DB is empty or model unavailable.
    Admin can add/edit FAQs via Django admin panel — no code change needed.
    """
    try:
        from apps.chatbot.models import FAQ
        db_faqs = {faq.question.lower(): faq.answer for faq in FAQ.objects.all()}
        if db_faqs:
            return {**FAQ_KNOWLEDGE, **db_faqs}  # DB entries override static ones
    except Exception:
        pass
    return FAQ_KNOWLEDGE


# ════════════════════════════════════════════════════════
# 5. Context Memory (Intent Chaining)
# ════════════════════════════════════════════════════════

def _get_last_intent(user_profile):
    """
    Fetch last detected intent from chat history.
    Used to resolve short follow-up messages (intent chaining).
    e.g. User: "When is my period?" → Bot: gives date.
         User: "How accurate is that?" → reuses prediction context.
    """
    last_msg = ChatMessage.objects.filter(
        user=user_profile, intent__isnull=False
    ).order_by("-timestamp").first()
    if last_msg:
        return last_msg.intent
    return None


# ════════════════════════════════════════════════════════
# 6. Confidence Interval Helper
# ════════════════════════════════════════════════════════

def _get_confidence_info(cycles):
    """Compute confidence interval from cycle data."""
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


# ════════════════════════════════════════════════════════
# 7. Personalized Response Helpers
# ════════════════════════════════════════════════════════

def _humanize_variability(var):
    """Convert raw variability number into human-readable interpretation."""
    if var is None:
        return ""
    if var < 1:
        return "That's exceptionally consistent — almost clock-like."
    elif var < 2:
        return "That's very regular — your cycle is highly predictable."
    elif var < 4:
        return "That's fairly normal — slight variation is completely expected."
    elif var < 6:
        return "There's noticeable variation — worth keeping an eye on."
    else:
        return "Your cycle shows significant variation — consider discussing with a doctor."


def _humanize_mean(mean):
    """Add human meaning to average cycle length."""
    if mean is None:
        return ""
    if 26 <= mean <= 30:
        return "That's right in the typical range."
    elif mean < 21:
        return "That's on the shorter side — worth monitoring."
    elif mean > 35:
        return "That's longer than typical — consider a check-up if consistent."
    else:
        return "That's within the normal range (21–35 days)."


# ════════════════════════════════════════════════════════
# 8. Main Chatbot Response
# ════════════════════════════════════════════════════════

def chatbot_response(message, user):
    """
    Fully upgraded context-aware NLP Chatbot.

    Processing pipeline:
      Step 1 → Emergency detection (rule-based, before NLP)
      Step 2 → Topic boundary check
      Step 3 → Intent detection (TF-IDF + n-grams + cosine similarity)
      Step 4 → Context memory for short follow-ups (intent chaining)
      Step 5 → Multi-level confidence response (High / Medium / Low)
      Step 6 → Intent handler with personalized responses
      Step 7 → DB-driven FAQ fallback
      Step 8 → Default fallback
    """
    msg = message.lower().strip()
    cycles = list(CycleRecord.objects.filter(user=user.userprofile).order_by("start_date"))

    # ── Step 1: Emergency Detection ──────────────────────
    emergency = _check_emergency(message)
    if emergency:
        return emergency

    # ── Step 2: Topic Boundary ───────────────────────────
    if not _is_on_topic(message):
        return BOUNDARY_RESPONSE

    # ── Step 3: Intent Detection ─────────────────────────
    intent, score = detect_intent(message)

    # ── Step 4: Intent Chaining (short follow-ups) ───────
    if intent is None and len(msg) < 15:
        last_intent = _get_last_intent(user.userprofile)
        if last_intent:
            intent = last_intent
            score = 0.0  # chained, not detected fresh

    # ── Step 5: Medium Confidence Hedge ─────────────────
    # If score is medium (0.35–0.60), prefix response with clarification
    hedged = score > 0 and score < HIGH_CONFIDENCE

    def _build_response(core_reply, intent_label=None):
        """Wrap with hedge prefix if medium confidence."""
        if hedged and intent_label:
            label_map = {
                "next_period": "your next period date",
                "regularity": "your cycle regularity",
                "confidence": "prediction accuracy",
                "average_cycle": "your average cycle length",
                "mood_suggestions": "mood and lifestyle tips",
                "variability": "your cycle variability",
                "emotional_state": "your emotional state",
                "pms_check": "your PMS status",
                "logged_cycles": "your logged cycle count",
            }
            label = label_map.get(intent_label, "that")
            return f"I think you're asking about {label}. {core_reply}"
        return core_reply

    # ── Step 6: Intent Handlers ──────────────────────────

    # Greeting
    if intent == "greeting":
        return "Hi! I can help you understand your cycle, predictions, or mood patterns. What would you like to check today?"

    # Gratitude
    if intent == "thanks":
        return "You're welcome! Keep tracking consistently — the more data you log, the smarter the predictions become."

    # Next period prediction
    if intent == "next_period":
        predicted = predict_next_start_date(cycles)
        if predicted:
            ci_lower, ci_upper = _get_confidence_info(cycles)
            reply = f"Your next period is expected around {predicted}."
            if ci_lower and ci_upper:
                reply += f" The confidence range is {ci_lower}–{ci_upper} days cycle length."
            return _build_response(reply, "next_period")
        return "I need at least 2 cycle records to predict your next period. Please log more cycles."

    # Cycle regularity
    if intent == "regularity":
        var = cycle_variability(cycles)
        v_type = variability_type(var)
        if var is None:
            return "I need at least 3 cycle records to analyze your cycle regularity."
        human = _humanize_variability(var)
        reply = (
            f"Your cycle variability is {var} days (standard deviation). "
            f"This is classified as: {v_type}. {human}"
        )
        return _build_response(reply, "regularity")

    # Confidence / accuracy
    if intent == "confidence":
        ci_lower, ci_upper = _get_confidence_info(cycles)
        if ci_lower and ci_upper:
            reply = (
                f"The predicted cycle length has a 95% confidence interval of "
                f"{ci_lower} to {ci_upper} days. "
                "This means the actual cycle length is expected to fall within this range."
            )
            return _build_response(reply, "confidence")
        return "I need more cycle data to compute a confidence interval."

    # Mean cycle length
    if intent == "average_cycle":
        mean = mean_cycle_length(cycles)
        if mean:
            human = _humanize_mean(mean)
            reply = f"Your average cycle length is {mean} days, based on {len(cycles)} logged cycles. {human}"
            return _build_response(reply, "average_cycle")
        return "I need at least 2 cycle records to calculate your average cycle length."

    # Mood / feel / suggestions
    if intent == "mood_suggestions":
        suggestions = infer_daily_suggestions(user, cycles)
        reply = " ".join(suggestions) if suggestions else "You seem fine today. Keep tracking!"
        return _build_response(reply, "mood_suggestions")

    # Variability
    if intent == "variability":
        var = cycle_variability(cycles)
        if var is not None:
            human = _humanize_variability(var)
            reply = (
                f"Your cycle variability is {var} days (standard deviation). "
                f"Classification: {variability_type(var)}. {human}"
            )
            return _build_response(reply, "variability")
        return "Log at least 3 cycles to compute variability."

    # Emotional state classification
    if intent == "emotional_state":
        from apps.ml_engine.emotional_state import EmotionalStateClassifier
        from apps.cycles.models import DailyLog
        latest_log = DailyLog.objects.filter(user=user.userprofile).order_by("-log_date").first()
        if latest_log:
            cycle_day = 14
            if cycles:
                cycle_day = max(1, min((latest_log.log_date - cycles[-1].start_date).days, 35))
            mood = latest_log.mood or "neutral"
            result = EmotionalStateClassifier.classify(cycle_day, [mood])
            reply = (
                f"Based on your latest log, your emotional state is: {result['state']} "
                f"({result['subtype']}). {result['suggestion']}"
            )
            return _build_response(reply, "emotional_state")
        return "I need at least one daily log to classify your emotional state. Please log today's check-in."

    # PMS check
    if intent == "pms_check":
        predicted = predict_next_start_date(cycles)
        if predicted:
            try:
                predicted_date = date.fromisoformat(str(predicted))
                days_until = (predicted_date - date.today()).days
                if 1 <= days_until <= 7:
                    reply = (
                        f"You are within the typical PMS window — your next period is predicted "
                        f"in about {days_until} day(s) ({predicted}). Common PMS symptoms include "
                        f"mood changes, bloating, fatigue, and headaches. Stay hydrated and get rest."
                    )
                elif days_until > 7:
                    reply = (
                        f"You are not currently in the typical PMS phase. Your next period is "
                        f"predicted around {predicted} ({days_until} days away). PMS usually "
                        f"occurs within 7 days before your period."
                    )
                else:
                    reply = (
                        f"Your predicted period date ({predicted}) has already passed or is today. "
                        f"If you haven't started yet, consider logging an update."
                    )
                return _build_response(reply, "pms_check")
            except (ValueError, TypeError):
                return "I couldn't parse the predicted date. Please ensure you have enough cycle data."
        return "I need at least 2 cycle records to check your PMS status. Please log more cycles."

    # Logged cycle count
    if intent == "logged_cycles":
        count = len(cycles)
        if count == 0:
            return "You haven't logged any cycles yet. Start by adding your first cycle record."
        reply = (
            f"You have {count} cycle{'s' if count > 1 else ''} logged in your history. "
            f"{'Great — the more data, the more accurate the predictions!' if count >= 3 else 'Log at least 3 for full prediction and variability analysis.'}"
        )
        return _build_response(reply, "logged_cycles")

    # ── Step 7: DB-driven FAQ fallback ───────────────────
    faq = _load_faq_knowledge()
    for key in faq:
        if key in msg:
            return faq[key]

    # ── Step 8: Default fallback ─────────────────────────
    return (
        "I'm not sure I understood that. I can help with predictions, cycle regularity, "
        "mood insights, or emotional state. Try rephrasing your question, or ask something like "
        "'when is my next period' or 'is my cycle regular'."
    )


# ════════════════════════════════════════════════════════
# 9. Save Chat Message (with confidence score)
# ════════════════════════════════════════════════════════

def save_chat_message(user_profile, user_message, system_response, intent=None, confidence_score=None):
    """
    Persist chat history to DB.
    Stores intent + confidence_score for analytics and context memory.
    """
    ChatMessage.objects.create(
        user=user_profile,
        user_message=user_message,
        system_response=system_response,
        intent=intent,
        confidence_score=confidence_score,
    )