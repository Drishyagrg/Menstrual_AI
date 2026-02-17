from apps.chatbot.knowledge import FAQ_KNOWLEDGE
from apps.cycles.models import CycleRecord
from apps.cycles.services import predict_next_start_date
from apps.predictions.services import infer_daily_suggestions

def chatbot_response(message, user):
    msg = message.lower()

    #1. Personal queries
    if "next period" in msg:
        cycles = list(CycleRecord.objects.filter(user=user.userprofile))
        predicted = predict_next_start_date(cycles)
        if predicted:
            return f"Your next period is expected around {predicted}."
        return "I need more cycle data to predict your next period."
        
        
    if "feel" in msg or "mood" in msg:
        cycles = list(CycleRecord.objects.filter(user=user.userprofile))
        suggestions = infer_daily_suggestions(user, cycles)
        return " ".join(suggestions) if suggestions else "You seem fine today."

    # 2. General info (retrieval-based)
    for key in FAQ_KNOWLEDGE:
        if key in msg:
            return FAQ_KNOWLEDGE[key]

    # 3. Default response
    return "I can help with mentrual health queries. Ask me about your cycle or symptoms!"