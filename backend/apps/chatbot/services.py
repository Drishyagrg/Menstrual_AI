from apps.chatbot.knowledge import FAQ_KNOWLEDGE
from apps.cycles.models import CycleRecord, ChatMessage
from apps.cycles.services import (
    predict_next_start_date,
    cycle_variability,
    variability_type,
    mean_cycle_length,
    confidence_interval,
)
from apps.predictions.services import infer_daily_suggestions
import numpy as np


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


def chatbot_response(message, user):
    """
    Rule-based Chatbot — Section 4.10.
    Handles:
    1. Next period prediction queries
    2. Cycle regularity queries
    3. Confidence interval / uncertainty
    4. Mood / feel queries → daily suggestions
    5. Variability queries
    6. General FAQ knowledge base
    7. Default fallback
    """
    msg = message.lower().strip()
    cycles = list(CycleRecord.objects.filter(user=user.userprofile).order_by("start_date"))

    # --- 1. Next period prediction ---
    if any(k in msg for k in ["next period", "when is my period", "period date", "next cycle"]):
        predicted = predict_next_start_date(cycles)
        if predicted:
            ci_lower, ci_upper = _get_confidence_info(cycles)
            reply = f"Your next period is expected around {predicted}."
            if ci_lower and ci_upper:
                reply += f" The confidence range is {ci_lower}–{ci_upper} days cycle length."
            return reply
        return "I need at least 2 cycle records to predict your next period. Please log more cycles."

    # --- 2. Cycle regularity ---
    if any(k in msg for k in ["regular", "irregular", "is my cycle"]):
        var = cycle_variability(cycles)
        v_type = variability_type(var)
        if var is None:
            return "I need at least 3 cycle records to analyze your cycle regularity."
        return (
            f"Your cycle variability (standard deviation) is {var} days. "
            f"This is classified as: {v_type}. "
            f"A variability below 2 days is regular; above 5 days is irregular."
        )

    # --- 3. Confidence / accuracy ---
    if any(k in msg for k in ["confidence", "accurate", "how sure", "uncertainty"]):
        ci_lower, ci_upper = _get_confidence_info(cycles)
        if ci_lower and ci_upper:
            return (
                f"The predicted cycle length has a 95% confidence interval of "
                f"{ci_lower} to {ci_upper} days. "
                "This means the actual cycle length is expected to fall within this range."
            )
        return "I need more cycle data to compute a confidence interval."

    # --- 4. Mean cycle length ---
    if any(k in msg for k in ["average", "mean cycle", "how long is my cycle"]):
        mean = mean_cycle_length(cycles)
        if mean:
            return f"Your average cycle length is {mean} days, based on {len(cycles)} logged cycles."
        return "I need at least 2 cycle records to calculate your average cycle length."

    # --- 5. Mood / feel / suggestions ---
    if any(k in msg for k in ["feel", "mood", "suggestion", "advice", "help me", "tips"]):
        suggestions = infer_daily_suggestions(user, cycles)
        return " ".join(suggestions) if suggestions else "You seem fine today. Keep tracking!"

    # --- 6. Variability ---
    if any(k in msg for k in ["variability", "std", "standard deviation"]):
        var = cycle_variability(cycles)
        if var is not None:
            return (
                f"Your cycle variability is {var} days (standard deviation). "
                f"Classification: {variability_type(var)}."
            )
        return "Log at least 3 cycles to compute variability."

    # --- 7. General FAQ knowledge base ---
    for key in FAQ_KNOWLEDGE:
        if key in msg:
            return FAQ_KNOWLEDGE[key]

    # --- 8. Default fallback ---
    return (
        "I can help with menstrual health queries. Try asking: "
        "'When is my next period?', 'Is my cycle regular?', "
        "'What does my variability mean?', or 'How do I feel today?'"
    )


def save_chat_message(user_profile, user_message, system_response):
    """Persist chat history to DB — matches ChatMessage in ER diagram."""
    ChatMessage.objects.create(
        user=user_profile,
        user_message=user_message,
        system_response=system_response,
    )